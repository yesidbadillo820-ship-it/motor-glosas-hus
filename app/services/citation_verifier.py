"""
citation_verifier.py — Valida que las normas y citas legales en el dictamen
correspondan al texto real del corpus normativa_completa.

Detecta 6 problemas comunes que la EPS usa para ratificar glosas:
  1. NORMA_INEXISTENTE — dictamen cita "Res. 9999/2099" que no existe
  2. ARTICULO_FUERA_DE_NORMA — cita Art. 47 de norma que no tiene Art. 47
  3. CITA_LITERAL_FALSA — texto entrecomillado «...» que no aparece literal
  4. CITA_VACIA — comillas atribuidas a una norma pero sin texto adentro
     («.»), que hasta el 18-08-2026 salían selladas como «cita verificada»
  5. CUPS_INEXISTENTE — código de procedimiento que no está en el catálogo
  6. FOLIO_INVENTADO — el dictamen afirma un folio que no aparece en los
     soportes leídos (20-08-2026); requiere que el llamador pase `evidencia`

Salida: lista de issues con severidad. La UI los muestra como warnings
debajo del dictamen y sugiere reformulación.

NO bloquea el envío — el gestor decide si corrige o ignora. Pero al menos
no manda el dictamen a ciegas con citas inventadas.
"""

import re
import unicodedata
import logging
from functools import lru_cache
from typing import Any, NamedTuple, Optional

from app.core.tz import ahora_utc
from app.services.tramos import _NO_EXISTE

logger = logging.getLogger("motor_glosas")


# Patrones de citación legal típicos en dictámenes ESE HUS
# Todos los patrones exigen \b al inicio: sin él, la alternativa "Res..."
# matcheaba la cola de palabras ("...TRES 500/2024") y la (T|C|SU) de
# sentencias se disparaba con la C final de "DEC. 4747/2007" — visto en
# producción 10-jun-2026: el dictamen citaba "MESA DE CONCILIACIÓN DE
# AUDITORÍA (ART. 20 DEC. 4747/2007)" y el verifier reportaba la sentencia
# fantasma "C-4747/2007" como NORMA_INEXISTENTE.
# 06-08-2026 — la palabra iba con tilde obligatoria y es la ÚNICA de las
# cinco que la lleva. El dictamen se radica en MAYÚSCULA SOSTENIDA y hay
# rutas que pierden la tilde: escrito "RESOLUCION 9999 DE 2030", el
# verificador ni siquiera lo contaba como cita, así que una resolución
# inventada salía con el sello «citas verificadas · 0 hallazgos».
# «RESOLUCIÓN 3047 DEL 2008» Y «RESOLUCIÓN No. 3047 DE 2008» (03-12-2026; lo primero se vio
# el 25-11-2026 y se dejó sin tocar). Con «del» en vez de «de», o con «No.» delante del
# número —que es como más se escribe—, ninguna de las cinco se contaba como cita: una norma
# inventada escrita así («Resolución No. 9999 del 2031») salía con «0 hallazgos», y un
# artículo que no existe («artículo 999 de la Ley 1438 del 2011») también.
#
# Los dos pedazos de abajo los comparten TODOS los patrones de este archivo que leen
# «tipo, número y año», para que ninguna comprobación lea menos que otra: lo que se revisa
# escrito con «de» se revisa igual escrito con «del»
# (`tests/test_services/test_el_revisor_lee_del_y_los_plurales.py`).
#
# Entre el nombre y el número: «No.», «N°», «Nº», «N.º», «N.», «Nro.», «Núm.», «Número».
_ANTES_DEL_NUMERO = r"(?:(?:N[úu]m(?:ero)?\.?|Nro\.?|N\.?[oº°]?\.?)\s*)?"
# «del» solo con el año entero detrás: «Resolución 3488 del 31-12-2025» (así nombra el
# motor la del Ministerio de Hacienda, `uvb.FUENTE_UVB_POR_VIGENCIA`) trae el día en que se
# expidió, y no es una resolución del año 31.
_DEL_ANIO = r"DEL\s+(?=\d{4}\b)"
PAT_RESOLUCION = re.compile(
    r"\bResoluci[óo]n\s+" + _ANTES_DEL_NUMERO + r"(\d{1,5})\s+del?\s+(\d{4})"
    r"|\bRes(?:oluci[óo]n)?\.?\s*(\d{1,5})\s*(?:[/\-]|\s+de\s+)\s*(\d{2,4})\b",
    re.IGNORECASE,
)
# La 2.ª alternativa acepta la abreviatura "Dec. 4747/2007" (antes solo
# "Decreto NNN/YYYY" — la forma abreviada ni se contaba como cita).
PAT_DECRETO = re.compile(
    r"\bDecreto\s+"
    + _ANTES_DEL_NUMERO
    + r"(\d{1,5})\s+del?\s+(\d{4})|\bDec(?:reto)?\.?\s*(\d{1,5})\s*(?:[/\-]|\s+de\s+)\s*(\d{2,4})\b",
    re.IGNORECASE,
)
# El lookbehind excluye "DECRETO-LEY 1795 DE 2000" / "DECRETO LEY ...":
# son DECRETOS con fuerza de ley, no leyes — el 11-jun-2026 el verifier
# extraía "Ley 1795 de 2000" del texto fijo DMBUG y la marcaba
# NORMA_INEXISTENTE ALTA (la norma real es el Decreto-Ley 1795/2000).
PAT_LEY = re.compile(
    # Ronda 7 (16-jun-2026 — fix R): los lookbehinds solo cubrían ASCII "-"
    # y espacio normal. Evidencia caso 9 FOMAG: el dictamen escribió
    # "Decreto‑Ley 1295/1994" con guión Unicode U+2011 (non-breaking
    # hyphen), saltando ambos lookbehinds, y el verifier marcaba
    # "Ley 1295/1994" como NORMA_INEXISTENTE ALTA. Ampliamos a todos los
    # guiones Unicode (U+002D, U+2010-U+2015) y espacios (regular, NBSP).
    r"(?<![Dd][Ee][Cc][Rr][Ee][Tt][Oo][\-‐‑‒–—―])"
    r"(?<![Dd][Ee][Cc][Rr][Ee][Tt][Oo][\s ])"
    r"\bLey\s+" + _ANTES_DEL_NUMERO + r"(\d{1,5})\s+del?\s+(\d{4})"
    r"|(?<![Dd][Ee][Cc][Rr][Ee][Tt][Oo][\-‐‑‒–—―])"
    r"(?<![Dd][Ee][Cc][Rr][Ee][Tt][Oo][\s ])"
    r"\bLey\s+(\d{1,5})[/\-](\d{2,4})",
    re.IGNORECASE,
)
PAT_ACUERDO = re.compile(
    r"\bAcuerdo\s+"
    + _ANTES_DEL_NUMERO
    + r"(\d{1,5})\s+del?\s+(\d{4})|\bAcuerdo\s+(\d{1,5})[/\-](\d{2,4})",
    re.IGNORECASE,
)
PAT_CIRCULAR = re.compile(
    r"\bCircular\s+"
    + _ANTES_DEL_NUMERO
    + r"(\d{1,5})\s+del?\s+(\d{4})|\bCircular\s+(\d{1,5})[/\-](\d{2,4})",
    re.IGNORECASE,
)
# 06-08-2026 — solo se reconocía la forma con barra o guion ("T-760/2008").
# La forma que escribe el motor en prosa —"Sentencia T-994 de 2029"— no se
# contaba como cita, así que una sentencia inventada pasaba sin revisar. Es
# la trampa que Yesid puso en la glosa CL0301 de FAMISANAR.
PAT_SENTENCIA = re.compile(
    r"(?:Sentencia\s+)?\b(T|C|SU)[\.\-]?\s*(\d{1,4})\s*(?:[/\-]|\s+de\s+)\s*(\d{2,4})\b",
    re.IGNORECASE,
)
# «DEL DECRETO» NO SE RECONOCÍA (24-08-2026). El patrón aceptaba «de la Ley»
# y «de Ley», pero no la contracción «del», que es la forma normal de escribir
# en español: «el artículo 87 DEL Decreto 2423 de 1996». Con esa forma solo se
# capturaba el número del artículo y la norma quedaba en blanco, así que la
# cita no se revisaba contra nada. Se agregan «del», «de los», «de las», el año
# escrito con barra («Decreto 2423/1996») y dos tipos de norma que faltaban.
#
# «ART. 5 RESOLUCIÓN 2284 DE 2023», SIN «DE LA» (05-10-2026, GL-4894). Así
# escribe el motor la lista «FUNDAMENTO NORMATIVO», un renglón por norma. Sin
# el «de la» la norma quedaba en blanco y el artículo terminaba colgado de la
# norma del renglón de arriba (ver `PAT_ARTICULO_DESPUES`). Se admite la norma
# pegada al artículo, separada solo por espacios en el mismo renglón.
#
# EL NÚMERO CON PUNTOS DEL DECRETO 780 (01-12-2026, Fase 1 del plan de normativa,
# MG-36). «EL ARTÍCULO 2.5.3.4.10 DEL DECRETO 780 DE 2016» se leía como «artículo
# 2», sin norma, y la cita no se revisaba contra nada. El número de un decreto
# único (libro, parte, título, capítulo, sección y artículo) se lee entero, y sus
# artículos se buscan por esa llave en el catálogo. Solo de cuatro a siete partes:
# «6.1» o «9.1.3» son numerales de un artículo, y siguen como estaban.
# No confundir con `_NUMERO_DE_ARTICULO`, más abajo: ese es el de la referencia con
# que empieza una cita literal, y acepta cualquier número con puntos y una letra.
_NUMERO_DEL_ARTICULO_CITADO = r"(?:\d{1,2}(?:\.\d{1,3}){3,6}|\d{1,4})"
PAT_ARTICULO = re.compile(
    r"(?:art(?:ículo|iculo|\.)\s*)(" + _NUMERO_DEL_ARTICULO_CITADO + r")"
    r"(?:(?:\s*(?:de\s+la|de\s+los|de\s+las|del|de)\s+|[ \t]+)"
    r"(Resoluci[óo]n|Ley|Decreto|Circular|Acuerdo)\s+" + _ANTES_DEL_NUMERO + r"(\d{1,5})"
    r"(?:\s+del?\s+|\s*[/\-]\s*)(\d{4}))?",
    re.IGNORECASE,
)
# LA NORMA ANTES QUE EL ARTÍCULO TAMPOCO SE RECONOCÍA (25-09-2026, GL-4645 de
# la HUS0000538275). El patrón de arriba lee «el artículo 2 DEL Decreto 1795 de
# 2000», pero no «el Decreto 1795 de 2000, artículo 12», que es como también
# escribe la IA. Con esa forma la norma quedaba en blanco, la cita no se
# revisaba contra nada y la pantalla decía «0 hallazgos» sobre un artículo que
# el motor no tiene. Se admite, entre la norma y el artículo, quién la expidió
# («… DEL MINISTERIO DE SALUD, ART. 1»).
#
# El artículo no se le atribuye a esa norma cuando trae detrás la suya propia
# («LEY 100 DE 1993, EN EL ARTÍCULO 10 DEL DECRETO 780»): ese lo lee el patrón
# de arriba. Tampoco un número con puntos («ARTÍCULO 2.5.3.4.1.1» del Decreto
# 780) se lee como «artículo 2». Un aviso falso apaga además el recordatorio
# «LÉALO COMO EL AUDITOR DE LA ENTIDAD», que sale solo sin hallazgos.
#
# NI DEL RENGLÓN DE ARRIBA, NI CON LA NORMA PEGADA DETRÁS (05-10-2026,
# GL-4894). En la lista «ART. 177 LEY 100 DE 1993 / ART. 5 RESOLUCIÓN 2284 DE
# 2023 / ART. 871 CÓDIGO DE COMERCIO» la pantalla dijo «Art. 5 LEY 100/1993» y
# «Art. 871 RESOLUCIÓN 2284/2023»: el patrón cruzaba el salto de renglón y le
# colgaba a cada norma el artículo de abajo, que trae pegada su propia norma.
# El mismo emparejamiento alimenta el dato «ese artículo NO EXISTE» que va a la
# IA (`articulos_que_no_existen`), así que un error acá es un dato falso allá.
# Ahora la norma y el artículo van en el mismo renglón, y el artículo no se le
# atribuye a esta norma cuando trae pegada otra («ART. 5 RESOLUCIÓN…»).
PAT_ARTICULO_DESPUES = re.compile(
    r"\b(Resoluci[óo]n|Ley|Decreto|Circular|Acuerdo)\s+" + _ANTES_DEL_NUMERO + r"(\d{1,5})"
    r"(?:\s+del?\s+|\s*[/\-]\s*)(\d{4})"
    r"(?:\s+del?\s+[^\d,.;:«»\n]{3,50}?)?"
    # Entre la norma y el artículo: espacios del mismo renglón, o una coma y
    # entonces sí el salto («LEY 1438 DE 2011,<br>ARTÍCULO 57»: la coma dice
    # que sigue la misma cita; revisión del 05-10).
    r"(?:[ \t]*,\s*|[ \t]*)(?:en\s+(?:su|el)\s+)?art(?:ículo|iculo|\.)\s*("
    + _NUMERO_DEL_ARTICULO_CITADO
    + r")\b"
    r"(?!\.\d)"
    r"(?![ \t]*(?:(?:de\s+la|de\s+los|de\s+las|del|de)\s+)?"
    r"(?:Resoluci[óo]n|Ley|Decreto|Circular|Acuerdo|C[óo]digo|Constituci[óo]n)\b)",
    re.IGNORECASE,
)


def _llave_de_la_cita(art, tipo, num, anio) -> tuple:
    # «DECRETO» y «Decreto», «RESOLUCIÓN» y «RESOLUCION», «002» y «2» son la
    # misma norma: un solo aviso.
    tipo_llano = unicodedata.normalize("NFKD", str(tipo or "")).encode("ascii", "ignore")
    return (str(art), tipo_llano.decode().upper(), str(num or "").lstrip("0"), str(anio))


# Lo que se quita de una transcripción antes de buscarla en la glosa: la
# aclaración «(SIC)» y los cortes «[...]», «(...)», «…».
_CORTES_DE_TRANSCRIPCION = re.compile(
    r"\(\s*SIC\s*\)|\[\s*(?:\.{3}|…)\s*\]|\(\s*(?:\.{3}|…)\s*\)|\.{3}|…", re.IGNORECASE
)


def _esta_en_lo_leido(cita: str, leido_normalizado: str) -> bool:
    """¿La cita es una transcripción de la glosa o de los soportes?

    Entera, o por pedazos cuando la transcripción lleva «(SIC)» o cortes
    «[...]»: cada pedazo de tres palabras o más tiene que estar en lo leído.
    """
    if not leido_normalizado:
        return False
    if _normalizar(cita) in leido_normalizado:
        return True
    pedazos = [_normalizar(p) for p in _CORTES_DE_TRANSCRIPCION.split(cita)]
    largos = [p for p in pedazos if len(p.split()) >= 3]
    return len(pedazos) > 1 and bool(largos) and all(p in leido_normalizado for p in largos)


def _un_aviso_por_hallazgo(issues: list[dict]) -> list[dict]:
    """El mismo hallazgo repetido sale una sola vez, con `veces` = cuántas.

    30-09-2026 (caso 5 de la prueba del auditor, POSITIVA): el escrito citó
    cinco veces la Resolución 2641 de 2024, derogada, y el recuadro mostró
    cinco veces el mismo aviso, palabra por palabra. Es un solo problema y se
    corrige una vez: la misma regla que ya seguían las citas de artículo
    (`_llave_de_la_cita`) y las citas vacías. Solo se juntan los avisos
    idénticos —mismo tipo, severidad, cita y explicación—; `veces` va solo
    cuando se repite.
    """
    unicos: dict[tuple, dict] = {}
    for i in issues:
        llave = (i.get("tipo"), i.get("severidad"), i.get("cita"), i.get("detalle"))
        if llave in unicos:
            unicos[llave]["veces"] = unicos[llave].get("veces", 1) + 1
        else:
            unicos[llave] = dict(i)
    return list(unicos.values())


def _pasa_del_ultimo(art_num, norma: dict) -> bool:
    """¿El número de artículo pasa del último de la norma (dato oficial)?"""
    ultimo = norma.get("ultimo_articulo")
    numero = str(art_num or "").strip()
    return bool(ultimo) and numero.isdigit() and int(numero) > int(ultimo)


def articulos_que_no_existen(texto: str) -> list[dict]:
    """Los artículos citados en `texto` que pasan del último de su norma.

    05-10-2026 (aprobado por Yesid, caso B14 de la batería): «el artículo 450
    de la Ley 1438 de 2011» no existe —esa ley termina en el 145—. Solo para
    las normas cuyo último artículo salió del texto oficial
    (`normativa_completa.ULTIMO_ARTICULO`); de las demás no se afirma nada.
    Lo usa el prompt para darle ese dato a la IA.
    """
    try:
        from app.services.normativa_completa import _TODAS_LAS_NORMAS as normas
    except Exception:  # noqa: BLE001 — sin corpus no se afirma nada
        return []
    hallados: list[dict] = []
    for art_num, norma_tipo, norma_num, norma_anio in _citas_de_articulo(texto or ""):
        if not (norma_tipo and norma_num and norma_anio):
            continue
        clave = _buscar_clave_norma(norma_tipo[:3].lower(), norma_num, norma_anio, normas)
        if not clave or not _pasa_del_ultimo(art_num, normas[clave]):
            continue
        hallado = {
            "articulo": str(art_num).strip(),
            "norma": clave,
            "ultimo": int(normas[clave]["ultimo_articulo"]),
            "fuente": normas[clave].get("ultimo_articulo_fuente", ""),
        }
        if hallado not in hallados:
            hallados.append(hallado)
    return hallados


def _citas_de_articulo(texto: str):
    """(artículo, tipo, número, año) de cada cita, en los dos órdenes, sin repetir."""
    vistas: set[tuple] = set()
    for m in PAT_ARTICULO.finditer(texto):
        cita = (m.group(1), m.group(2), m.group(3), m.group(4))
        if _llave_de_la_cita(*cita) not in vistas:
            vistas.add(_llave_de_la_cita(*cita))
            yield cita
    for m in PAT_ARTICULO_DESPUES.finditer(texto):
        cita = (m.group(4), m.group(1), m.group(2), m.group(3))
        if _llave_de_la_cita(*cita) not in vistas:
            vistas.add(_llave_de_la_cita(*cita))
            yield cita


# ── El artículo que no existe, usado como fundamento (14-10-2026) ──
#
# Batería b5dd0fd1, SM-04. «CONFORME AL ARTÍCULO 30 DE LA LEY 1751 DE 2015, QUE
# ESTABLECE QUE LAS CONSULTAS DE CONTROL NO ESTÁN SUJETAS A LÍMITE…» salía LISTO,
# con el mismo aviso BAJA que la refutación correcta («la entidad invoca el
# artículo 30, que no existe»). El aviso BAJA es a propósito (Yesid, 05-10): la
# refutación no se puede borrar. Pero el escrito que se apoya en un artículo que
# no existe le está inventando una norma al documento que se radica.
#
# Se distinguen así, y solo marca (no reescribe nada):
# - es refutación si la oración, o la que sigue, dice que ESE ARTÍCULO no existe
#   («QUE NO EXISTE», «ESE ARTÍCULO NO EXISTE», «INEXISTENTE», «EL SUPUESTO
#   ARTÍCULO», «LA LEY TERMINA EN EL 26», «TIENE 26 ARTÍCULOS»…);
# - es lo que dijo la entidad si la entidad es quien lo cita («LA ENTIDAD
#   SOSTIENE QUE EL ARTÍCULO 30…», «LA GLOSA SE FUNDA EN…»), si la oración se lo
#   atribuye («SEGÚN LA ENTIDAD», «…, DICE LA ENTIDAD,»), si detrás dice
#   «INVOCADO POR…» o «ADUCIDO EN LA OBJECIÓN», o si la cita va entre comillas
#   y lo de adentro es de la glosa;
# - es fundamento del hospital si la cita va detrás de «CONFORME AL», «DE
#   CONFORMIDAD CON», «A LA LUZ DEL», «TAL COMO LO ESTABLECE», «CONSAGRADO EN»…
#   o si el artículo es el sujeto de un verbo de contenido («EL ARTÍCULO 30…
#   DISPONE QUE»).
#
# 14-10-2026, revisión en contra del arreglo (R-SM04-a y R-SM04-b). La primera
# versión miraba palabras sueltas y se equivocaba para los dos lados:
# - cualquier «NO EXISTE» o «NO HAY UN» de la oración contaba como refutación,
#   y en N15 eso es justo lo que el hospital le atribuiría al artículo
#   («CONFORME AL ARTÍCULO 30…, NO EXISTE LÍMITE MENSUAL»): salía LISTO;
# - «LA GLOSA», «LA EPS» o «CITA» en cualquier lugar antes de la cita la daban
#   por dicha de la entidad («LA GLOSA ES IMPROCEDENTE CONFORME AL ARTÍCULO
#   30…»): salía LISTO;
# - «ESA LEY VA HASTA EL ARTÍCULO 26», «TERMINA EN EL 26» o «, DICE LA ENTIDAD,»
#   no se reconocían, y una refutación correcta gastaba el segundo intento.
# Ahora la negación tiene que hablar del artículo o de la norma, y la entidad
# tiene que ser la que lo cita.
_NIEGA_EL_ARTICULO = re.compile(
    r"\bINEXISTENTES?\b"
    # «ESE ARTÍCULO NO EXISTE», «TAL DISPOSICIÓN NO FORMA PARTE DE LA LEY»
    r"|\b(?:ESE|ESTE|DICHO|TAL|AQUEL|EL\s+(?:CITADO|MENCIONADO|REFERIDO|INVOCADO|ALUDIDO))\s+"
    r"(?:ART[ÍI]CULO|ART\.|PRECEPTO|NUMERAL|DISPOSICI[ÓO]N)(?![A-ZÁÉÍÓÚÑ])[^.;]{0,60}?"
    r"\bNO\s+(?:EXISTE|FIGURA|CONSTA|APARECE|FORMA\s+PARTE|HACE\s+PARTE|SE\s+ENCUENTRA|EST[ÁA])"
    # «NO EXISTE TAL ARTÍCULO», «ESA NORMA NO TIENE ESE ARTÍCULO»
    r"|\bNO\s+(?:EXISTE|HAY|FIGURA|APARECE|TIENE|CONTIENE|TRAE|INCLUYE)\s+"
    r"(?:UN\s+|EL\s+|ESE\s+|ESTE\s+|TAL\s+|DICHO\s+|NING[ÚU]N\s+)?(?:ART[ÍI]CULO|ART\.|PRECEPTO)"
    # «EL ARTÍCULO 30 NO FIGURA EN ESA LEY»
    r"|\bNO\s+(?:EXISTE|FIGURA|APARECE|CONSTA|SE\s+ENCUENTRA)\s+EN\s+(?:LA|ESA|DICHA|ESTA|TAL)\s+"
    r"(?:LEY|NORMA|RESOLUCI[ÓO]N|DECRETO)"
    # Dónde termina la norma: «TERMINA EN EL 26», «VA HASTA EL ARTÍCULO 26»,
    # «TIENE 26 ARTÍCULOS», «SU ÚLTIMO ARTÍCULO ES EL 26».
    r"|\b(?:TERMINA|CULMINA|CONCLUYE|FINALIZA|ACABA)\s+EN\s+EL\s+(?:ART|\d)"
    r"|\b(?:LLEGA|VA|SE\s+EXTIENDE|ALCANZA)\s+(?:SOLO\s+|S[ÓO]LO\s+|[ÚU]NICAMENTE\s+|APENAS\s+)?"
    r"HASTA\s+EL\s+(?:ART|\d)"
    r"|\b(?:TIENEN?|CONSTAN?\s+DE|CUENTAN?\s+CON|CONTIENEN?)\s+"
    r"(?:SOLO\s+|S[ÓO]LO\s+|[ÚU]NICAMENTE\s+|APENAS\s+)?"
    r"(?:\d{1,4}|VEINTI\w+|DIECI\w+|TREINTA|CUARENTA|CINCUENTA|SESENTA|SETENTA|OCHENTA"
    r"|NOVENTA|CIENTO|CIEN|DOSCIENT\w+|TRESCIENT\w+)(?:\s+Y\s+\w+)?\s+ART[ÍI]CULOS\b"
    r"|\b[ÚU]LTIMO\s+ART[ÍI]CULO\b[^.;]{0,40}?\bES\s+EL\s+(?:ART[ÍI]CULO\s+)?\d",
    re.IGNORECASE,
)


def articulos_que_el_escrito_no_refuta(escrito: str, texto_glosa: str) -> list[dict]:
    """Los artículos que no existen, citados por la entidad, que el escrito no dice
    que no existen (en el formato de `articulos_que_no_existen`).

    28-10-2026 (batería del 28-10, N15; Yesid: «dale, haz la tanda de la batería»).
    La entidad citó el artículo 30 de la Ley 1751 (que termina en el 26). El motor
    ya se lo da a la IA como dato verificado, y dos de tres escritos no lo decían:
    «LA SUPUESTA LIMITACIÓN… CITADA EN EL ARTÍCULO 30… NO SE AJUSTA A LA NORMATIVA».
    Cuenta como dicho una oración que niega el artículo o la norma
    (`_NIEGA_EL_ARTICULO`, «EL SUPUESTO ARTÍCULO 30») y nombra el artículo o el
    número de la norma. Solo marca: no reescribe nada."""
    from html import unescape

    faltan: list[dict] = []
    # El papel final llega en HTML: sin las etiquetas, las oraciones se parten igual.
    plano = " ".join(unescape(re.sub(r"<[^>]+>", " ", escrito or "")).split())
    oraciones = re.split(r"(?<=[.;])\s+", plano)
    for a in articulos_que_no_existen(texto_glosa or ""):
        numero = re.search(r"\d{2,5}", a["norma"])
        nombra = re.compile(
            rf"\bART[ÍI]CULO\s+{re.escape(a['articulo'])}\b|\bART\.\s*{re.escape(a['articulo'])}\b"
            + (rf"|\b{numero.group(0)}\b" if numero else ""),
            re.IGNORECASE,
        )
        supuesto = re.compile(
            rf"\b(?:SUPUEST|PRETENDID|PRESUNT)[OA]\s+ART[ÍI]CULO\s+{re.escape(a['articulo'])}\b",
            re.IGNORECASE,
        )
        # «EL ARTÍCULO 30… NO EXISTE»: el artículo como sujeto de «NO EXISTE».
        sujeto = re.compile(
            rf"\bART[ÍI]CULO\s+{re.escape(a['articulo'])}\b[^.;]{{0,80}}?"
            + _NO_EXISTE_COMO_SUJETO.pattern,
            re.IGNORECASE,
        )

        # Como en la regla de la refutación (14-10-2026): la negación puede ir en la
        # oración que nombra el artículo o en la que sigue («…EL ARTÍCULO 30 DE LA LEY
        # 1751 LIMITA… ESA LEY TERMINA EN EL ARTÍCULO 26»).
        def _niega(o: str) -> bool:
            return bool(_NIEGA_EL_ARTICULO.search(o) or supuesto.search(o) or sujeto.search(o))

        if not any(
            nombra.search(o)
            and (_niega(o) or (k + 1 < len(oraciones) and _niega(oraciones[k + 1])))
            for k, o in enumerate(oraciones)
        ):
            faltan.append(a)
    return faltan


# «EL SUPUESTO ARTÍCULO 30»: el adjetivo pegado a la cita.
_SUPUESTO_DELANTE = re.compile(
    r"\b(?:SUPUEST|PRETENDID|PRESUNT)[OA]S?\s+(?:[A-ZÁÉÍÓÚÑ]+\s+)?$", re.IGNORECASE
)
# «…DE 2015, QUE NO EXISTE», «…, EL CUAL NO EXISTE EN EL REGLAMENTO»
_RELATIVA_QUE_LO_NIEGA = re.compile(
    r"^\s*[,(]?\s*(?:QUE|EL\s+CUAL|LA\s+CUAL)\s+(?:[A-ZÁÉÍÓÚÑ]+\s+){0,2}?"
    r"NO\s+(?:EXISTE|FIGURA|CONSTA|APARECE|FORMA\s+PARTE|HACE\s+PARTE|SE\s+ENCUENTRA)\b",
    re.IGNORECASE,
)
# El artículo como sujeto de «NO EXISTE»: detrás no viene un sustantivo («NO
# EXISTE LÍMITE» es otra cosa), sino un signo o «EN…», «PUES…».
_NO_EXISTE_COMO_SUJETO = re.compile(
    r"\bNO\s+(?:EXISTE|FIGURA|CONSTA|APARECE|FORMA\s+PARTE|HACE\s+PARTE|SE\s+ENCUENTRA)\b"
    r"(?=\s*(?:[,.;:)]|$)|\s+(?:EN|DENTRO|COMO|PUES|PORQUE|YA\s+QUE|DADO\s+QUE"
    r"|JUR[ÍI]DICAMENTE|NORMATIVAMENTE|Y)\b)",
    re.IGNORECASE,
)
_QUIEN_GLOSA = (
    r"(?:LA\s+ENTIDAD(?:\s+PAGADORA|\s+RESPONSABLE\s+DEL?\s+PAGO)?|LA\s+EPS|LA\s+ARL"
    r"|LA\s+GLOSA|LA\s+OBJECI[ÓO]N|LA\s+AUDITOR[ÍI]A|LA\s+ASEGURADORA|LA\s+PAGADORA"
    r"|EL\s+PAGADOR|EL\s+AUDITOR|LA\s+ADMINISTRADORA|LA\s+OBSERVACI[ÓO]N|EL\s+FONDO"
    r"|EL\s+MOTIVO(?:\s+DE\s+(?:LA\s+)?(?:GLOSA|OBJECI[ÓO]N))?)"
)
# La entidad como sujeto del verbo con el que cita: «LA ENTIDAD SOSTIENE QUE…»,
# «LA GLOSA SE FUNDA EN…», «LA EPS FUNDAMENTA SU RECLAMO EN…». El verbo no puede
# llevar artículo delante («LA GLOSA», «LA CITA» son sustantivos) ni «LO»
# («COMO LO SEÑALA» es lo que dice la norma).
_LA_ENTIDAD_LO_CITA = re.compile(
    r"\b" + _QUIEN_GLOSA + r"\b[^.;]{0,40}?"
    r"(?<!\bLA\s)(?<!\bUNA\s)(?<!\bSU\s)(?<!\bESTA\s)(?<!\bESA\s)(?<!\bLO\s)"
    r"\b(?:SE\s+)?(?:SOSTIENE|SOSTUVO|AFIRMA|AFIRM[ÓO]|ALEGA|ALEG[ÓO]|INVOCA|INVOC[ÓO]|ADUCE"
    r"|ADUJO|FUNDA|FUND[ÓO]|FUNDAMENTA|FUNDAMENT[ÓO]|PRETENDE|ARGUMENTA|ARGUMENT[ÓO]|ESGRIME"
    r"|CITA|CIT[ÓO]|MENCIONA|MENCION[ÓO]|INDICA|INDIC[ÓO]|SE[ÑN]ALA|SE[ÑN]AL[ÓO]|DICE|DIJO"
    r"|EXPRESA|MANIFIESTA|ASEGURA|CONSIDERA|ESTIMA|OBJETA|OBJET[ÓO]|GLOSA|GLOS[ÓO]|RECLAMA"
    r"|APOYA|BASA|SUSTENTA|AMPARA|ESCUDA|INTERPRETA|ENTIENDE|REFIERE|PLANTEA|EXPONE|REMITE)\b",
    re.IGNORECASE,
)
# Entre el verbo de la entidad y la cita, lo que dice que ya habla el hospital.
_YA_HABLA_EL_HOSPITAL = re.compile(
    r";|\b(?:PERO|SIN\s+EMBARGO|NO\s+OBSTANTE|EMPERO|EN\s+CAMBIO|POR\s+EL\s+CONTRARIO"
    r"|AL\s+CONTRARIO|CONTRARIO\s+A|MIENTRAS\s+QUE|PUES|PORQUE|YA\s+QUE|DADO\s+QUE"
    r"|TODA\s+VEZ\s+QUE|PUESTO\s+QUE|COMOQUIERA\s+QUE|LO\s+CIERTO\s+ES|EN\s+REALIDAD"
    r"|DESCONOCE|OLVIDA|IGNORA)\b",
    re.IGNORECASE,
)
# En cualquier lugar de la oración: «SEGÚN LA ENTIDAD», «A DECIR DE LA EPS»,
# «…, DICE LA ENTIDAD,», «SEGÚN ELLA».
_SE_LO_ATRIBUYE_A_LA_ENTIDAD = re.compile(
    r"\b(?:SEG[ÚU]N|A\s+DECIR\s+DE|EN\s+PALABRAS\s+DE|A\s+JUICIO\s+DE|EN\s+CRITERIO\s+DE"
    r"|EN\s+CONCEPTO\s+DE|EN\s+SENTIR\s+DE|EN\s+LA\s+VERSI[ÓO]N\s+DE)\s+(?:"
    + _QUIEN_GLOSA
    + r"|ELLA)\b"
    r"|[,(]\s*(?:DICE|DIJO|AFIRMA|SOSTIENE|ALEGA|ADUCE|ARGUMENTA|PRETENDE|INDICA|SE[ÑN]ALA"
    r"|MANIFIESTA|ASEGURA)\s+" + _QUIEN_GLOSA + r"\b",
    re.IGNORECASE,
)
# Detrás de la cita: «INVOCADO POR LA ENTIDAD», «(ADUCIDO EN LA OBJECIÓN)»,
# «QUE LA ENTIDAD ALEGA», «EN EL QUE SE FUNDA LA GLOSA».
_LO_INVOCO_OTRO = re.compile(
    r"^[^.;]{0,40}?\b(?:INVOCAD|CITAD|ALEGAD|ADUCID|ESGRIMID|MENCIONAD)[OA]S?\s+(?:POR|EN)\b"
    r"|^[^.;]{0,40}?\bQUE\s+(?:" + _QUIEN_GLOSA + r"\s+)?(?:INVOCA|CITA|ALEGA|ADUCE|ESGRIME"
    r"|MENCIONA)\b"
    r"|^[^.;]{0,40}?\b(?:EN|SOBRE)\s+(?:EL\s+|LA\s+)?(?:QUE|CUAL)\s+(?:SE\s+)?(?:FUNDA"
    r"|FUNDAMENTA|APOYA|BASA|SUSTENTA)\s+" + _QUIEN_GLOSA + r"\b",
    re.IGNORECASE,
)
# La voz de la glosa transcrita: «SE GLOSA CONFORME AL…», «MOTIVO DE OBJECIÓN: …».
_TRANSCRIBE_LA_GLOSA = re.compile(
    r"\bSE\s+GLOS[AÓ]\b|\b(?:MOTIVO|OBSERVACI[ÓO]N)\b[^.;:]{0,30}:", re.IGNORECASE
)
_FUNDAMENTO_DELANTE = re.compile(
    r"(?:CONFORME\s+(?:AL?|CON)|DE\s+CONFORMIDAD\s+(?:CON|AL?)|DE\s+ACUERDO\s+(?:CON|AL?)"
    r"|ACORDE\s+(?:CON|AL?)|EN\s+VIRTUD\s+DEL?|CON\s+FUNDAMENTO\s+EN|CON\s+SUSTENTO\s+EN"
    r"|AL\s+TENOR\s+DEL?|CON\s+BASE\s+EN|EN\s+LOS\s+T[ÉE]RMINOS\s+DEL?|SEG[ÚU]N"
    r"|A\s+LA\s+LUZ\s+DEL?|AL\s+AMPARO\s+DEL?|POR\s+MANDATO\s+DEL?|EN\s+CONCORDANCIA\s+CON"
    r"|EN\s+ARMON[ÍI]A\s+CON|EN\s+APLICACI[ÓO]N\s+DEL?|LO\s+DISPUESTO\s+(?:EN|POR)"
    r"|(?:AMPARAD|CONSAGRAD|PREVIST|ESTABLECID|CONTEMPLAD|DISPUEST|RECOGID|REGULAD"
    r"|GARANTIZAD|RECONOCID|ORDENAD|SUSTENTAD|FUNDAD|FUNDAMENTAD|RESPALDAD|APOYAD)[OA]S?"
    r"\s+(?:EN|POR)"
    r"|(?:TAL\s+)?(?:Y\s+)?COMO\s+LO\s+(?:ESTABLECE|DISPONE|SE[ÑN]ALA|PREV[ÉE]|CONSAGRA"
    r"|ORDENA|INDICA|PRESCRIBE|CONTEMPLA|DETERMINA|EXIGE|GARANTIZA|RECONOCE)"
    r"|(?:SE\s+)?(?:FUNDAMENTA|FUNDA|APOYA|BASA|SUSTENTA|AMPARA)\b[^.;,]{0,40}?\s+EN)"
    r"\s+(?:LO\s+DISPUESTO\s+(?:EN|POR)\s+)?(?:EL\s+|LA\s+|LOS\s+|LAS\s+)?$",
    re.IGNORECASE,
)


def _verbo_de_contenido_detras() -> "re.Pattern[str]":
    """«…DE 2015 DISPONE QUE», «…DE 2015, QUE ESTABLECE»: el artículo dice algo."""
    return re.compile(
        r"^[^.;]{0,40}?(?:[,\s]+)(?:QUE\s+)?(?:" + _VERBOS_DE_ATRIBUCION + r"|LIMITAN?"
        r"|RESTRINGEN?|EXIMEN?|AMPARAN?)\b",
        re.IGNORECASE,
    )


def _tramo_de_la_oracion(texto: str, ini: int, fin: int) -> tuple[int, int]:
    """Dónde empieza y termina la oración que contiene [ini, fin)."""
    desde = 0
    for m in _FIN_DE_ORACION.finditer(texto, 0, ini):
        desde = m.end()
    m = _FIN_DE_ORACION.search(texto, fin)
    return desde, (m.start() if m else len(texto))


def _entre_comillas_de_la_glosa(texto: str, ini: int, fin: int, evidencia: Optional[str]) -> bool:
    """¿La cita va dentro de «…» (o “…”) y lo de adentro está en la glosa?

    Sin la evidencia (el revisor corrido suelto) no se puede comprobar; la
    transcripción la juzga entonces el revisor de citas literales (MG-08).
    """
    for abre, cierra in (("«", "»"), ("“", "”")):
        a = texto.rfind(abre, 0, ini)
        if a < 0 or texto.rfind(cierra, 0, ini) > a:
            continue
        c = texto.find(cierra, fin)
        if c < 0:
            continue
        if evidencia is None:
            return True
        adentro = _normalizar(texto[a + 1 : c])
        return bool(adentro) and adentro in _normalizar(evidencia)
    return False


def _lo_usa_como_fundamento(
    texto: str, ini: int, fin: int, evidencia: Optional[str] = None
) -> bool:
    """¿La cita en [ini, fin) es fundamento propio del escrito? (SM-04)."""
    desde, hasta = _tramo_de_la_oracion(texto, ini, fin)
    oracion = texto[desde:hasta]
    siguiente = _oracion_de(texto, hasta + 1, hasta + 1) if hasta < len(texto) else ""
    antes, despues = texto[desde:ini], texto[fin:hasta]
    fundamento_delante = bool(_FUNDAMENTO_DELANTE.search(antes))
    # 1) Lo refuta: la oración, o la que sigue, dice que el artículo no existe.
    if _NIEGA_EL_ARTICULO.search(oracion) or _NIEGA_EL_ARTICULO.search(siguiente):
        return False
    if _SUPUESTO_DELANTE.search(antes) or _RELATIVA_QUE_LO_NIEGA.search(despues):
        return False
    if not fundamento_delante:
        # «EL ARTÍCULO 30…, QUE LIMITARÍA LAS CONSULTAS, NO FIGURA EN ESA LEY»: el
        # artículo es el sujeto del «NO FIGURA», si antes no dijo lo que dispone.
        niega = _NO_EXISTE_COMO_SUJETO.search(despues)
        dice = _verbo_de_contenido_detras().search(despues)
        if niega and (not dice or niega.start() < dice.end()):
            return False
    # 2) Lo cita la entidad, o es la glosa transcrita.
    if _entre_comillas_de_la_glosa(texto, ini, fin, evidencia):
        return False
    if _SE_LO_ATRIBUYE_A_LA_ENTIDAD.search(oracion) or _LO_INVOCO_OTRO.search(despues):
        return False
    # «LA ENTIDAD SOSTIENE QUE…», «SE GLOSA CONFORME AL…»: siempre que entre eso y
    # la cita no haya vuelto a hablar el hospital («…, PERO CONFORME AL…»).
    for patron in (_LA_ENTIDAD_LO_CITA, _TRANSCRIBE_LA_GLOSA):
        for m in patron.finditer(antes):
            tramo = antes[m.end() :]
            if len(tramo) <= 120 and not _YA_HABLA_EL_HOSPITAL.search(tramo):
                return False
    # 3) El hospital se apoya en él.
    return fundamento_delante or bool(_verbo_de_contenido_detras().search(despues))


def _oracion_que_lo_usa_como_fundamento(
    texto: str, art, tipo, num, anio, evidencia: Optional[str] = None
) -> Optional[str]:
    """La primera oración que usa ese artículo como fundamento propio, o None."""
    llave = _llave_de_la_cita(art, tipo, num, anio)
    tramos = [
        m.span()
        for m in PAT_ARTICULO.finditer(texto)
        if m.group(2) and _llave_de_la_cita(m.group(1), m.group(2), m.group(3), m.group(4)) == llave
    ] + [
        m.span()
        for m in PAT_ARTICULO_DESPUES.finditer(texto)
        if _llave_de_la_cita(m.group(4), m.group(1), m.group(2), m.group(3)) == llave
    ]
    for ini, fin in sorted(tramos):
        if _lo_usa_como_fundamento(texto, ini, fin, evidencia):
            return re.sub(r"\s+", " ", _oracion_de(texto, ini, fin)).strip()
    return None


# Texto entrecomillado — chevrones franceses « » preferidos en el motor
PAT_CITA_LITERAL = re.compile(r"«([^«»]{15,800})»")
# 18-08-2026 — LA COMILLA VACÍA NO LA VEÍA NADIE.
# El patrón de arriba exige 15 caracteres adentro. «.» tiene uno, así que ni
# siquiera se contaba como cita: pasaba invisible por las cuatro revisiones.
# Caso real de ese día (NUEVA EPS, glosa de tarifa de $12.000): el dictamen
# salió con «EN VIRTUD DE ART. 168 LA LEY 100 DE 1993, QUE DISPONE «.»» y con
# el sello «7 citas verificadas · 0 hallazgos» debajo. La IA abrió comillas
# para citar el artículo y no escribió nada.
# Los chevrones en este repositorio solo se usan para citar, así que cualquiera
# vacío es sospechoso. Con comillas rectas o curvas se exige además el verbo
# normativo delante, para no confundirse con una comilla suelta del texto.
PAT_CITA_VACIA_CHEVRON = re.compile(r"«([^«»]{0,14})»")
PAT_CITA_VACIA_ATRIBUIDA = re.compile(
    r"(?:ESTABLECE|DISPONE|SEÑALA|SENALA|CONSAGRA|REZA|INDICA|PRECEPT[ÚU]A|"
    r"RECUERDA|PREV[ÉE]|CONTEMPLA|ORDENA|DETERMINA|ESTIPULA|PACTA|REAFIRMA|"
    r"PRESCRIBE)"
    r"\s*(?:QUE\s*)?(?:TEXTUALMENTE\s*)?:?\s*"
    r"[\"“‘']([^\"“”‘’']{0,14})[\"”’']",
    re.IGNORECASE,
)
# Citas "textuales" con comillas dobles/simples ATRIBUIDAS a una norma o
# cláusula (ESTABLECE/DISPONE/SEÑALA/...). Auditoría 10-jun-2026 P0-1:
# la red solo cubría chevrones, así que "CLÁUSULA 12 DEL CONTRATO QUE
# ESTABLECE: 'LAS PARTES SE OBLIGAN A NO REBATIR...'" (fabricada y
# autodestructiva) y los arts. 44/45/46 L1438 con texto inventado entre
# comillas dobles se radicaban sin una sola alarma. Se exige el verbo
# de atribución para no flaggear citas del texto de la glosa misma
# ("LA AFIRMACIÓN DE QUE '...'" no es una cita normativa).
PAT_CITA_ATRIBUIDA = re.compile(
    r"(?:ESTABLECE|DISPONE|SEÑALA|SENALA|CONSAGRA|REZA|INDICA|PRECEPT[ÚU]A|"
    # 06-08-2026: faltaban los verbos con que el motor introduce una cita
    # cuando no la atribuye a una norma concreta. Ver PAT_CITA_AUTOATRIBUIDA.
    r"RECUERDA|PREV[ÉE]|CONTEMPLA|ORDENA|DETERMINA|ESTIPULA|PACTA|"
    # 23-11-2026 (HUS0000574652): «EN VIRTUD DE LA LEY 1751/2015, ARTÍCULO 17,
    # SE REAFIRMA QUE “LA AUTONOMÍA PROFESIONAL ES INALIENABLE…”». El art. 17 no
    # dice eso, y la cita ni se revisaba: «REAFIRMA» no estaba en la lista.
    r"REAFIRMAN?)"
    r"\s*(?:QUE\s*)?(?:TEXTUALMENTE\s*)?:?\s*"
    r"[\"“‘']([^\"“”‘’']{15,800})[\"”’']",
    re.IGNORECASE,
)
# Cita que se atribuye a sí misma: el sujeto normativo va DENTRO de las
# comillas, así que no hay verbo de atribución delante y las dos redes
# anteriores no la veían.
#
# Prueba real del 06-08-2026, glosa de sanción de COOSALUD:
#
#   SE RECUERDA QUE “EL CONTRATO ESTABLECE QUE LAS SANCIONES POR
#   INCUMPLIMIENTO SOLO PODRÁN APLICARSE CUANDO EXISTAN DISPOSICIONES
#   CONTRACTUALES ESPECÍFICAS”.
#
# Nadie había cargado ese contrato. El dictamen se entregó con el sello
# «7 citas contra corpus · 0 hallazgos», que es peor que no revisar: le dice
# al auditor que está verificado.
#
# Se exige que la cita ARRANQUE con el sujeto normativo y tenga cuerpo
# (≥40 chars). Una cita del texto de la glosa ("no se evidencia epicrisis")
# no empieza así y no se toca.
#
# 28-09-2026, sexta corrida de la HUS0000538275 (AU0602, GL-4652). El
# verificador marcó dos citas inventadas y dejó pasar una tercera, que
# empezaba sin artículo:
#
#   “ARTÍCULO 56 DE LA LEY 1438 DE 2011 ESTABLECE QUE LA IPS TIENE DERECHO A
#   RESPONDER A LAS GLOSAS SIN RESTRICCIONES INDEBIDAS”
#
# Se acepta también «ARTÍCULO 56 DE…» / «ART. 2 DEL…» al comienzo: es la
# norma nombrándose a sí misma, nunca una transcripción. La transcripción
# fiel arranca con el encabezado («ARTÍCULO 57. TRÁMITE DE GLOSAS…»), que el
# corpus no guarda, y por eso esa forma no se toca.
PAT_CITA_AUTOATRIBUIDA = re.compile(
    r"[\"“«‘']\s*("
    r"(?:(?:EL|LA|LOS|LAS)\s+"
    r"(?:CONTRATO|CL[ÁA]USULA|LEY|RESOLUCI[ÓO]N|DECRETO|ART[ÍI]CULO|"
    r"CIRCULAR|ACUERDO|MANUAL|ANEXO|SENTENCIA)\b"
    r"|(?:ART[ÍI]CULO|ART\.)\s*\d+[A-Z]?\s+DEL?\s)"
    r"[^\"“”«»‘’']{40,800})"
    r"[\"”»’']",
    re.IGNORECASE,
)
# La tercera forma, que ninguna de las dos anteriores veía: la referencia va
# DETRÁS de la cita, entre paréntesis. Caso 5 de la prueba del auditor
# (30-09-2026, POSITIVA):
#
#   SE CITAN TEXTUALMENTE LAS NORMAS APLICABLES: “EL DERECHO A LA SALUD ES UN
#   DERECHO FUNDAMENTAL QUE DEBE SER GARANTIZADO POR EL ESTADO” (ART. 2 LEY
#   1751 DE 2015). “LOS PLANES DE BENEFICIOS DEBEN INCLUIR…” (ART. 48 LEY 100
#   DE 1993). “LOS PROCEDIMIENTOS INCLUIDOS EN EL CUPS…” (ART. 12 RESOLUCIÓN
#   2641 DE 2024).
#
# Las tres inventadas, y el recuadro no dijo nada de ninguna.
#
# Lo que se exige, para no marcar lo que no es (revisión del 30-09):
# - el paréntesis ARRANCA con un artículo («(ART. 2 …»). El prompt manda citar
#   entre comillas la descripción del CUPS con su resolución, o el nombre de un
#   sistema con su decreto: «“…” (RESOLUCIÓN 2706 DE 2025)» no es la
#   transcripción de un artículo, y no se toca;
# - lo entrecomillado NO está en la glosa ni en los soportes: el prompt también
#   manda transcribir entre comillas la confesión del auditor;
# - la “«…»” anidada la revisa la red de chevrones (PAT_CITA_LITERAL).
# Por lo segundo, esta forma solo se revisa cuando llega la evidencia: en la
# revisión final, la que ve el auditor y la que bloquea. En las demás llamadas
# (el Quality Gate, la limpieza de citas) no se mira, y así ninguna red borra ni
# reescribe por ella: la limpieza de citas borra las oraciones que nombran la
# norma de una cita marcada, también las correctas.
PAT_CITA_REFERIDA_DETRAS = re.compile(
    r"[\"“‘'](?!\s*«)\s*([^\"“”‘’']{15,800})[\"”’']\s*\(\s*ART(?:[ÍI]CULO|\.)?\s*\d",
    re.IGNORECASE,
)
# La cuarta forma (05-10-2026, batería del 05-10, aprobada por Yesid): la
# referencia va DELANTE, sin verbo. B32-3 (PPL) salió «LISTO» con:
#
#   SEGÚN LO DISPUESTO EN LA LEY 100 DE 1993, ART. 48, “LOS PLANES DE SALUD
#   DEBEN GARANTIZAR LA COBERTURA…”; LA LEY 1438 DE 2011, ART. 57, “LOS
#   BENEFICIARIOS TIENEN DERECHO A LA REVISIÓN…”; Y EL DECRETO 780 DE 2016,
#   ART. 5, “LOS CONTRATOS DE PRESTACIÓN DE SERVICIOS DEBEN ESPECIFICAR…”.
#
# Las tres inventadas. También en el otro orden: «ARTÍCULO 57 DE LA LEY 1438 DE
# 2011: “…”». Se trata como la de la referencia detrás: solo en la revisión
# final, con la evidencia, y sin que ninguna red la reescriba.
_NORMA_CON_NUMERO = (
    r"(?:LEY|DECRETO|RESOLUCI[ÓO]N|ACUERDO|CIRCULAR)\s+(?:N[°O.]*\s*)?\d{1,5}\s*(?:DE|/)\s*\d{4}"
)
# 03-11-2026 (lote del 03-11, SO0601): «ARTÍCULO 1603 DEL CÓDIGO CIVIL: ‘LOS
# CONTRATOS DEBEN CUMPLIRSE DE BUENA FE’» salía sin revisar, porque un código no
# lleva número ni año. El artículo dice «deben EJECUTARSE de buena fe».
_CODIGO_O_CONSTITUCION = (
    r"(?:C[ÓO]DIGO\s+(?:CIVIL|DE\s+COMERCIO|SUSTANTIVO\s+DEL\s+TRABAJO|GENERAL\s+DEL\s+PROCESO"
    r"|PENAL|DE\s+PROCEDIMIENTO\s+ADMINISTRATIVO(?:\s+Y\s+DE\s+LO\s+CONTENCIOSO"
    r"\s+ADMINISTRATIVO)?)|CONSTITUCI[ÓO]N\s+POL[ÍI]TICA(?:\s+DE\s+COLOMBIA)?)"
)
_NORMA_O_CODIGO = r"(?:" + _NORMA_CON_NUMERO + r"|" + _CODIGO_O_CONSTITUCION + r")"
PAT_CITA_REFERIDA_DELANTE = re.compile(
    r"(?:\b" + _NORMA_O_CODIGO + r"\s*,\s*ART(?:[ÍI]CULO|\.)?\s*\d+[A-Z]?"
    r"|\bART(?:[ÍI]CULO|\.)\s*\d+[A-Z]?\s+(?:DE\s+LA|DEL)\s+" + _NORMA_O_CODIGO + r")"
    r"\s*[,:]\s*[\"“‘'](?!\s*«)\s*([^\"“”‘’']{15,800})[\"”’']",
    re.IGNORECASE,
)
# La quinta y la sexta (07-10-2026, batería nueva del 06-10, N11, una ARL). Las
# dos salieron «LISTO» con una cláusula del contrato inventada entre comillas:
#
#   ADEMÁS, "CLÁUSULA 5 DEL CONTRATO N.º 0525 DE 2017 ESTABLECE QUE LA TARIFA
#   PACTADA SOAT –15 % SERÁ DE APLICACIÓN OBLIGATORIA PARA LOS MEDICAMENTOS
#   INCLUIDOS EN EL PLAN DE BENEFICIOS."
#
#   EN EL CONTRATO SE LEE TEXTUALMENTE: “CLÁUSULA 5 DEL CONTRATO ESTABLECE QUE
#   LA COBERTURA INTEGRAL DE ACCIDENTES DE TRABAJO INCLUYE TODOS LOS
#   MEDICAMENTOS RELACIONADOS CON EL EVENTO”.
#
# La cláusula de POSITIVA que tiene el motor para una glosa CO es la del Objeto,
# con otro texto. PAT_CITA_AUTOATRIBUIDA pide «LA»/«EL» delante, y «LEE» no
# está entre los verbos de PAT_CITA_ATRIBUIDA. Como «ARTÍCULO 56 DE LA LEY…», la
# cláusula que se nombra a sí misma («CLÁUSULA 5 DEL CONTRATO…») nunca es una
# transcripción: la fiel arranca con el encabezado («CLÁUSULA QUINTA. OBJETO:»),
# y esa no se toca. Se revisan como la de la referencia detrás: solo en la
# revisión final, con la evidencia, y sin que ninguna red las reescriba.
_ORDINAL_DE_CLAUSULA = (
    r"(?:PRIMERA|SEGUNDA|TERCERA|CUARTA|QUINTA|SEXTA|S[ÉE]PTIMA|OCTAVA|NOVENA"
    r"|D[ÉE]CIMA(?:\s+[A-ZÁÉÍÓÚ]+)?|UND[ÉE]CIMA|DUOD[ÉE]CIMA|VIG[ÉE]SIMA(?:\s+[A-ZÁÉÍÓÚ]+)?)"
)
PAT_CITA_CLAUSULA_SIN_ARTICULO = re.compile(
    r"[\"“«‘']\s*("
    r"CL[ÁA]USULA\s+(?:N[°ºO.]*\s*)?(?:\d+[A-Z]?|" + _ORDINAL_DE_CLAUSULA + r")\s+DEL?\s"
    r"[^\"“”«»‘’']{40,800})"
    r"[\"”»’']",
    re.IGNORECASE,
)
PAT_CITA_QUE_SE_LEE = re.compile(
    r"\bSE\s+LEE\s*(?:TEXTUALMENTE\s*)?:?\s*[\"“‘'](?!\s*«)\s*([^\"“”‘’']{15,800})[\"”’']",
    re.IGNORECASE,
)
# 07-10-2026 (revisión adversarial). La cita de una cláusula: el patrón con que
# la limpieza de cláusulas transcritas (`glosa_service._RE_CLAUSULA_TRANSCRITA`)
# encuentra la oración. Qué citas de esa oración se miran lo dice `comillas_de`,
# que empareja cada comilla con la suya (`_emparejar`).
CITA_DE_CLAUSULA = r"\bCL[ÁA]USULA\b[^.<>]{0,200}?[«\"“](?P<cita>[^«»\"“”]{20,})[»\"”]"
# Lo que se compara al pie de la letra en la limpieza: la cita que transcribe.
# Una más corta («OCTAVA, NUMERAL 3», «PLAZOS») la revisa el revisor de citas.
_LETRAS_DE_UNA_TRANSCRIPCION = 20
# Los puntos suspensivos con que se recorta una cita: «…», «...», «[…]»,
# «(…)», «. . .» y los dos puntos seguidos que también usa la IA («LEY 1438 DE
# 2011.. PARÁGRAFO»). Parten la cita en trozos que se buscan por separado.
_RE_PUNTOS_SUSPENSIVOS = re.compile(
    r"\[\s*(?:…|\.(?:\s*\.){1,})\s*\]|\(\s*(?:…|\.(?:\s*\.){2,})\s*\)|…|\.(?:\s\.){2,}|\.{2,}"
)
# Las anotaciones de quien cita no son texto de la norma: se QUITAN, y lo de
# antes y lo de después tiene que seguir pegado en la norma (2.ª ronda: como
# corte, «…EN LA PRESENTE CLÁUSULA (SUBRAYADO FUERA DE TEXTO) EXONERA…»
# escondía el «NO» que faltaba).
# 3.ª ronda: solo las palabras de una anotación. Con cualquier cosa detrás,
# «(SUBRAYADO FUERA DE TEXTO Y SIN GLOSA ALGUNA)» se quitaba entero y el
# agregado no se revisaba.
_MARCA_DE_ANOTACION = (
    r"(?:SUBRAYAD[OA]S?|SUBRAYAS?|NEGRILLAS?|NEGRITAS?|RESALTAD[OA]S?|DESTACAD[OA]S?"
    r"|[ÉE]NFASIS|CURSIVAS?|MAY[ÚU]SCULAS?)"
)
_PALABRA_DE_ANOTACION = (
    r"(?:" + _MARCA_DE_ANOTACION + r"|Y|E|FUERA|DE|DEL|TEXTO|ORIGINAL|A[ÑN]ADID[OA]S?"
    r"|AGREGAD[OA]S?|PROPI[OA]S?|NUESTR[OA]S?|ES|SON|LO|LA|LAS|EL|LOS|INTENCIONAL|POR|CON"
    r"|PARTE|QUIEN|SUSCRIBE|CITA|M[ÍI][OA]S?|EN|ESTE|ESTA|ESCRITO|DOCUMENTO)"
)
_ANOTACIONES_DE_QUIEN_CITA = re.compile(
    r"[(\[]\s*(?:(?:LO\s+)?"
    + _MARCA_DE_ANOTACION
    + r"\b(?:[\s,]+"
    + _PALABRA_DE_ANOTACION
    + r"\b)*|SIC)\s*[)\]]"
    r"|,?\s*ETC\.?\s*$",
    re.IGNORECASE,
)
# Un trozo suelto que es una referencia, no texto copiado: «… ART. 168», «(LEY 100)».
_TROZO_DE_REFERENCIA = re.compile(
    r"^\W*(?:(?:ART[ÍI]CULO|ART)\.?\s*\d+[\w.]*|(?:LEY|DECRETO|RESOLUCI[ÓO]N)\s+[\d.]+"
    r"(?:\s+DE\s+\d{4})?)\W*$",
    re.IGNORECASE,
)
# Lo que mide un pedazo de cita para que la huella de cada pasada lo compare:
# tres palabras. En la revisión final cuentan también los más cortos.
_MIN_PALABRAS_DEL_PEDAZO = 3
_MIN_LETRAS_DEL_PEDAZO = 12
# Las palabras que una copia con cambios chicos tiene que conservar iguales
# (`_alinear`). Con menos, lo que coincide es una frase de cajón («DE
# CONFORMIDAD CON LO ESTABLECIDO EN EL…») y la cita es inventada.
_MIN_PALABRAS_QUE_COINCIDEN = 5
_MIN_LETRAS_QUE_COINCIDEN = 30
# Lo copiado que basta para saber de dónde salió la cita aunque el resto no
# vuelva a coincidir (el art. 5 de la Res. 2284 con un final inventado).
_PALABRAS_DE_UNA_COPIA_LARGA = 12
_PALABRA = re.compile(r"\w+")
# La referencia con que empieza una cita que se nombra a sí misma: «EL ARTÍCULO
# 168 DE LA LEY 100 DE 1993:», «ARTÍCULO 57 DE LA LEY 1438 DE 2011.»,
# «ARTÍCULO 56 DE LA LEY 1438 DE 2011 ESTABLECE QUE». Se quita antes de buscar
# la cita en el corpus (revisión del 28-09).
#
# 07-10-2026 (revisión adversarial): también el número con puntos del Decreto
# 780 («ARTÍCULO 2.5.3.4.3.3 DEL DECRETO 780 DE 2016:»), la forma en que el
# propio prompt escribe la referencia («ART. 168 LEY 100 DE 1993:») y la norma
# antes del artículo («LEY 100 DE 1993, ART. 168:»). Con esas formas, el texto
# verdadero del artículo salía como «puede ser una cita inventada». Siempre con
# el nombre de la norma: «ARTÍCULO 23 EL MINISTERIO DEFINIRÁ…» no es una
# referencia, y quitarla dejaría sin revisar una frase inventada (2.ª ronda:
# con «[^:.]{0,80}» y un número con puntos se comía la frase inventada que
# seguía).
_NUMERO_DE_ARTICULO = r"\d+(?:\.\d+)*[A-Z]?"
_NORMA_CON_SU_ANIO = (
    r"(?:(?:LEY|DECRETO|RESOLUCI[ÓO]N|ACUERDO|CIRCULAR)"
    r"(?:\s+ESTATUTARIA|\s+[ÚU]NICO\s+REGLAMENTARIO(?:\s+DEL?\s+SECTOR\s+SALUD)?)?\s+"
    r"(?:N[°ºOÚU.]*\s*(?:MERO\s*)?)?[\d.]+(?:(?:\s+DE\s+|\s*/\s*)\d{4})?"
    r"|DECRETO[\s\-]LEY(?:\s+[\d.]+(?:\s+DE\s+\d{4})?)?)"
)
# 3.ª ronda: entre la norma y el texto, el nombre con que el motor le presenta
# la norma a la IA («(DECRETO ÚNICO REGLAMENTARIO SECTOR SALUD)», «(MINSALUD)»),
# el título del artículo («– TRÁMITE DE GLOSAS:»), «COMPILADO EN EL DECRETO
# 780 DE 2016» y el verbo con dos puntos («DISPONE:»). Producción los quitaba
# con cualquier cosa de hasta 80 letras; aquí el paréntesis y el título tienen
# que ser los de una norma del corpus (`_cola_de_la_referencia_valida`): un
# «(QUE OBLIGA A PAGAR TODO SIN GLOSA)» no es un nombre y se revisa.
_VERBO_DE_LA_REFERENCIA = (
    r"(?:ESTABLECE|DISPONE|SE[ÑN]ALA|INDICA|PRECEPT[ÚU]A|CONSAGRA|ORDENA|EXPRESA|PRESCRIBE)"
)
_QUIEN_EXPIDE_LA_NORMA = (
    r"(?:\s+DEL?\s+(?:MINISTERIO\s+DE\s+(?:LA\s+)?(?:PROTECCI[ÓO]N\s+SOCIAL|SALUD"
    r"(?:\s+Y\s+PROTECCI[ÓO]N\s+SOCIAL)?)|CONGRESO(?:\s+DE\s+LA\s+REP[ÚU]BLICA)?"
    r"|SUPERINTENDENCIA\s+NACIONAL\s+DE\s+SALUD))?"
)


def _prefijo_de_referencia(con_cola: bool) -> "re.Pattern[str]":
    cola = (
        (
            _QUIEN_EXPIDE_LA_NORMA + r"(?:\s*\((?P<nombre>[^()]{1,90})\))?"
            r"(?:\s*,?\s*COMPILAD[OA]\s+EN\s+(?:EL\s+)?DECRETO\s+780\s+DE\s+2016)?"
            r"(?:\s*,?\s*(?:MODIFICAD[OA]|SUBROGAD[OA]|ADICIONAD[OA]|REGLAMENTAD[OA])\s+POR\s+"
            r"(?:EL\s+|LA\s+)?(?:(?:ART[ÍI]CULO|ART\.)\s*"
            + _NUMERO_DE_ARTICULO
            + r"\s+(?:DE\s+LA\s+|DEL\s+)?)?"
            + _NORMA_CON_SU_ANIO
            + r")?"
            # El título del artículo: «– TRÁMITE DE GLOSAS:», «. ATENCIÓN INICIAL
            # DE URGENCIAS.»
            r"(?:\s*[.–—\-]\s*(?P<titulo>[^:.()\d]{3,60}?)(?=\s*[:.]))?"
        )
        if con_cola
        else ""
    )
    return re.compile(
        r"^\s*(?:"
        r"(?:EL\s+)?(?:ART[ÍI]CULO|ART\.)\s*"
        + _NUMERO_DE_ARTICULO
        + r"\s*,?\s+(?:DEL?\s+)?(?:LA\s+)?"
        + _NORMA_CON_SU_ANIO
        + cola
        + r"(?:\s*[:.,\-–—]\s*|\s+"
        + _VERBO_DE_LA_REFERENCIA
        + r"(?:\s+LO\s+SIGUIENTE)?(?:\s*:\s*|\s+(?:QUE\s+)?))"
        r"|(?:LA\s+|EL\s+)?"
        + _NORMA_CON_SU_ANIO
        + r"\s*,?\s*(?:ART[ÍI]CULO|ART\.)\s*"
        + _NUMERO_DE_ARTICULO
        + r"\s*[:.\-–—]\s*"
        r")",
        re.IGNORECASE,
    )


# Con la cola (nombre, título, «MODIFICADO POR…») y, si la cola no es la de
# una norma del corpus, sin ella: así un primer renglón corto del artículo
# («. LAS ENTIDADES RESPONSABLES DEL PAGO.») no se toma por un título.
_PREFIJO_DE_REFERENCIA = _prefijo_de_referencia(con_cola=True)
_PREFIJO_DE_REFERENCIA_SIN_COLA = _prefijo_de_referencia(con_cola=False)
# Limpia HTML para comparar texto plano
PAT_HTML = re.compile(r"<[^>]+>")
# Las etiquetas que en pantalla parten el renglón.
_PAT_FIN_DE_RENGLON = re.compile(
    r"<\s*(?:br\s*/?|/\s*(?:div|p|li|tr|h[1-6]|table|ul|ol))\s*>", re.IGNORECASE
)


# 05-10-2026 (revisión): el escrito que REBATE una norma derogada también la
# nombra. «LA RESOLUCIÓN 2641 DE 2024 NO ES EL PLAN DE BENEFICIOS SINO LA CUPS
# DE 2025» es justo lo que el motor le enseña a la IA, y con la fecha del
# servicio salía como hallazgo grave y dejaba el escrito NO LISTO. Si la
# oración que la nombra dice que no rige o no aplica, se queda en aviso.
_LA_DA_POR_NO_VIGENTE = re.compile(
    r"DEROGAD|NO\s+(?:EST[ÁA]\s+)?VIGENTE|YA\s+NO\s+RIGE|NO\s+RIGE|DEJ[ÓO]\s+DE\s+REGIR"
    r"|PERDI[ÓO]\s+(?:SU\s+)?VIGENCIA|RIGI[ÓO]\s+HASTA|VIGENTE\s+HASTA"
    r"|NO\s+ES\s+(?:EL|LA)\b|NO\s+(?:LE\s+)?(?:APLICA|ES\s+APLICABLE|RESULTA\s+APLICABLE)"
    r"|SUSTITUID|REEMPLAZAD|EN\s+LUGAR\s+DE",
    re.IGNORECASE,
)
# Dónde termina una oración: un punto seguido de mayúscula (no el de «RES.»,
# «ART.», «NO.» ni el de una cifra) o un salto de renglón.
_FIN_DE_ORACION = re.compile(
    r"(?<!\bRES)(?<!\bART)(?<!\bNO)(?<!\bDEC)(?<!\bNUM)(?<!\bLIT)(?<!\bINC)"
    r"\.(?=\s+[A-ZÁÉÍÓÚÑ«“\"(])|\n",
    re.IGNORECASE,
)


def _oracion_de(texto: str, ini: int, fin: int) -> str:
    """La oración del texto que contiene el pedazo [ini, fin)."""
    desde = 0
    for m in _FIN_DE_ORACION.finditer(texto, 0, ini):
        desde = m.end()
    m = _FIN_DE_ORACION.search(texto, fin)
    hasta = m.start() if m else len(texto)
    return texto[desde:hasta]


# ── La oración que el motor dicta, si la IA la pone entre chevrones (13-11-2026) ──
#
# MG-08: «entre comillas, solo lo que el motor le entrega a la IA». Desde el 13-11
# el motor le entrega la oración de la fórmula de MG-01, lista para copiar
# (`glosa_service.oracion_de_la_formula`), y le pide escribirla sin comillas. Si
# la IA se las pone con chevrones, esto la tomaba por la cita inventada de una
# norma, y el pedido del segundo intento decía «Quita esa cita. No repitas ese
# texto, ni entre comillas ni sin ellas»: justo la oración que el escrito tiene
# que llevar. No es la cita de una norma: es lo que dice el hospital, con las
# palabras que el motor le dio.
#
# Vale solo la oración completa y sola dentro de los chevrones, y solo si su
# oración no se la atribuye a nada: «EL ARTÍCULO 57 ESTABLECE QUE «EL HOSPITAL
# VERIFICARÁ…»» y «…» (ART. 57 DE LA LEY 1438) se siguen revisando, porque
# ninguna norma dice eso. Una prueba la compara con la que dicta el motor.
# 26-11-2026 (P-251, MG-25): la oración ya no ofrece reconocer el valor.
_ES_LA_ORACION_QUE_DICTA_EL_MOTOR = re.compile(
    r"^\s*EL\s+HOSPITAL\s+VERIFICAR[ÁA]\s+EL\s+REGISTRO\s+"
    r"(?:DE\s+CADA\s+[A-ZÁÉÍÓÚÑ]+|DEL\s+SERVICIO|DE\s+LAS\s+CANTIDADES\s+DEL\s+SERVICIO)"
    r"\s+Y\s+LO\s+PONDR[ÁA]\s+A\s+DISPOSICI[ÓO]N\s+DE\s+LA\s+ENTIDAD\s+EN\s+LA\s+MESA\s+DE\s+"
    r"CONCILIACI[ÓO]N\s*\.?\s*$",
    re.IGNORECASE,
)
# Lo que hace de una frase entre comillas la cita de una fuente: que su oración
# nombre una norma, el contrato o una cláusula, o traiga el verbo con que se cita.
_SE_LA_ATRIBUYE_A_ALGO = re.compile(
    r"\b(?:ARTS?\.|(?:ART[ÍI]CULOS?|LEY(?:ES)?|DECRETOS?|RESOLUCI[ÓO]N(?:ES)?|CIRCULAR(?:ES)?"
    r"|ACUERDOS?|CL[ÁA]USULAS?|CONTRATOS?|MANUAL(?:ES)?|ANEXOS?|SENTENCIAS?|C[ÓO]DIGOS?"
    r"|CONSTITUCI[ÓO]N|NORMA(?:S|TIVA|TIVAS|TIVIDAD)?|DISPOSICI[ÓO]N(?:ES)?|REGLAMENTOS?"
    r"|ESTATUTOS?|JURISPRUDENCIA"
    r"|ESTABLECEN?|DISPONEN?|SE[ÑN]ALAN?|CONSAGRAN?|REZAN?|INDICAN?|PRECEPT[ÚU]AN?|RECUERDAN?"
    r"|PREV[ÉE]N?|CONTEMPLAN?|ORDENAN?|DETERMINAN?|ESTIPULAN?|PACTAN?|REAFIRMAN?|PRESCRIBEN?"
    r"|TEXTUALMENTE|LITERALMENTE|LEE)\b)",
    re.IGNORECASE,
)


def _es_la_oracion_dictada_sin_atribuir(texto: str, ini: int, fin: int, contenido: str) -> bool:
    """¿Lo que va entre los chevrones [ini, fin) es la oración de la fórmula que
    dicta el motor, y su oración no se la atribuye a ninguna fuente?"""
    if not _ES_LA_ORACION_QUE_DICTA_EL_MOTOR.match(contenido):
        return False
    desde = 0
    for m in _FIN_DE_ORACION.finditer(texto):
        if m.end() > ini:
            break
        desde = m.end()
    resto = texto[fin:]
    if contenido.rstrip().endswith("."):
        # La oración cerró adentro de las comillas: detrás solo cuenta la
        # referencia pegada entre paréntesis, «…» (ART. 57 DE LA LEY 1438).
        pegado = re.match(r"\s*\([^)]{0,200}\)", resto)
        despues = pegado.group(0) if pegado else ""
    else:
        m = _FIN_DE_ORACION.search(resto)
        despues = resto[: m.start()] if m else resto
    return not _SE_LA_ATRIBUYE_A_ALGO.search(texto[desde:ini] + " " + despues)


def _citas_entre_chevrones(texto: str) -> list[str]:
    """Lo que va entre chevrones, menos la oración que el propio motor dicta."""
    return [
        m.group(1)
        for m in PAT_CITA_LITERAL.finditer(texto)
        if not _es_la_oracion_dictada_sin_atribuir(texto, m.start(), m.end(), m.group(1))
    ]


def _como_fecha(valor):
    """Una fecha (date) a partir de date, datetime o «aaaa-mm-dd»; None si no."""
    from datetime import date, datetime

    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str) and valor.strip():
        try:
            return datetime.strptime(valor.strip()[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


# 13-10-2026 (batería 9c39ebc3, DER-3) — LA NORMA DEROGADA SE MIRA EN EL
# ESCRITO, NO EN LO QUE ESCRIBE EL MOTOR.
#
# La tabla «📎 RELACIÓN DE SOPORTES» la arma el motor: sus filas nombran la
# Res. 948/2026 (RIPS) y la Res. 2335/2023 (estancia, diagnóstico,
# procedimientos), y no llega a DGH (`exportar_dgh` corta ahí). Daban por
# explicada la Res. 2275 o la 3047 que el escrito citaba pelada; y como la
# tabla siempre está cuando hay fecha del RIPS (el RIPS sale del mismo índice),
# con la atención en junio el escrito salía LISTO. Es la misma marca con que la
# red de la norma derogada separa el escrito de la tabla desde el 29-09
# (`glosa_service._MARCA_DE_LA_TABLA_DE_SOPORTES`). La tabla termina donde
# empieza la sección de otro código (`multi_codigo._wrap_seccion_html`), que sí
# es escrito.
_MARCA_DE_LA_TABLA_DE_SOPORTES = "📎 RELACIÓN DE SOPORTES"
_FIN_DE_LA_TABLA_DE_SOPORTES = re.compile(r"═══|ARGUMENTACI[ÓO]N\s+JUR[ÍI]DICA", re.IGNORECASE)
# El paréntesis que dice hasta cuándo rigió la norma: el que le pone la red
# (`glosa_service._NORMAS_DEROGADAS_SIN_REGLA`) o uno igual escrito por la IA.
# Con la atención desde la derogatoria no explica nada: dice que la norma no
# rige para este servicio, y el escrito se apoya en ella.
_REGLA_DE_LA_FECHA = re.compile(
    r"\(\s*VIGENTE\s+PARA\s+SERVICIOS\s+ANTERIORES\s+AL\b[^()]*\)", re.IGNORECASE
)


def _en_blanco(texto: str, tramos) -> str:
    """El texto con esos tramos en blanco: las posiciones no se corren."""
    for ini, fin in tramos:
        texto = texto[:ini] + " " * (fin - ini) + texto[fin:]
    return texto


def _tramos_de_la_tabla_de_soportes(texto: str) -> list[tuple[int, int]]:
    """Dónde va la tabla de soportes del motor en el texto sin HTML."""
    tramos: list[tuple[int, int]] = []
    ini = texto.find(_MARCA_DE_LA_TABLA_DE_SOPORTES)
    while ini != -1:
        fin_m = _FIN_DE_LA_TABLA_DE_SOPORTES.search(texto, ini)
        fin = fin_m.start() if fin_m else len(texto)
        tramos.append((ini, fin))
        ini = texto.find(_MARCA_DE_LA_TABLA_DE_SOPORTES, fin)
    return tramos


def _quitar_html(s: str) -> str:
    """El texto del escrito, un renglón de pantalla por renglón.

    05-10-2026 (GL-4918, HUS0000549506). Antes todo quedaba en un solo
    renglón, y la lista «FUNDAMENTO NORMATIVO», que va una norma por renglón
    («LEY 1751 DE 2015 ART. 2» y debajo «RESOLUCIÓN 2284 DE 2023»), se leía
    «LEY 1751 DE 2015 ART. 2 RESOLUCIÓN 2284 DE 2023». El revisor le pegó el
    art. 2 a la resolución de abajo y avisó «Art. 2 RESOLUCIÓN 2284/2023». Los
    patrones de artículo ya no cruzan el renglón (ver `PAT_ARTICULO`), pero
    eso solo sirve si el renglón llega. El salto que la IA deja dentro de un
    párrafo no parte nada en pantalla, así que sigue siendo un espacio.
    """
    s = re.sub(r"[\r\n]+", " ", s or "")
    s = _PAT_FIN_DE_RENGLON.sub("\n", s)
    s = PAT_HTML.sub(" ", s)
    s = re.sub(r"[^\S\n]+", " ", s)
    s = re.sub(r" ?\n[\s]*", "\n", s)
    return s.strip()


_MARCA_DE_NUMERO = re.compile(r"\b(?:n|no|nro|num|numero)\b\s*\.?\s*(?=\d)")


def _normalizar(s: str) -> str:
    """Lower + sin acentos + sin puntuación + sin espacios extras para
    comparar fragmentos sin sufrir por mayúsculas/tildes/comillas."""
    if not s:
        return ""
    # «1°», «1º», «1o» y «1.» son lo mismo, y «N°», «Nº» y «n.°» también
    # (07-10-2026, revisión adversarial). Se borra el signo, sin volverlo una
    # palabra: así las palabras siguen siendo las mismas que ve `_PALABRA`.
    repl = str.maketrans("áéíóúñÁÉÍÓÚÑ", "aeiounAEIOUN")
    s = s.translate(repl).replace("°", "").replace("º", "").replace("ª", "").lower()
    s = re.sub(r"(\d)o\b", r"\1", s)
    # «N° 5», «No. 5», «Nro. 5» y «NÚMERO 5» son el mismo número (3.ª ronda: la
    # base dice «contrato No. 0525» y la IA escribe «N° 0525»).
    s = _MARCA_DE_NUMERO.sub("num ", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _normalizadas(texto: str, palabras: list) -> list[str]:
    """Cada palabra de `palabras` (`_PALABRA` sobre el texto) normalizada como
    en el texto entero: «No. 5» da «num 5», igual que en la norma o la cláusula
    con que se compara. Si el texto entero no parte igual, palabra por palabra."""
    w = _normalizar(texto).split()
    return w if len(w) == len(palabras) else [_normalizar(m.group(0)) for m in palabras]


_PREFIJO_UPPER = {
    # forma corta usada por verificar_citas (tipo_label[:3].lower())
    "ley": "LEY",
    "dec": "DECRETO",
    "res": "RESOLUCION",
    "acu": "ACUERDO",
    "cir": "CIRCULAR",
    # forma larga, por si algún caller futuro pasa el tipo completo
    "decreto": "DECRETO",
    "resolucion": "RESOLUCION",
    "acuerdo": "ACUERDO",
    "circular": "CIRCULAR",
}


def _buscar_clave_norma(tipo: str, numero: str, anio: str, normas: dict) -> Optional[str]:
    """Mapea (tipo, número, año) a la clave en _TODAS_LAS_NORMAS.

    El corpus actual usa MAYORITARIAMENTE el formato upper-words:
      "LEY 100 DE 1993", "LEY 1438 DE 2011", "DECRETO 4747 DE 2007",
      "ACUERDO 002 DE 2001 CSSFFMM", "CIRCULAR 025 DE 2024".
    También intentamos snake_case ("ley_1438_2011") por compatibilidad.

    El fallback antiguo matcheaba por sustring numérico → "138" caía dentro
    de "LEY 1438 DE 2011" como falso positivo. Ahora se exige que el número
    aparezca como token entre espacios o como segmento entre guiones bajos.
    """
    n = numero.lstrip("0") or numero
    tipo_l = tipo.lower()
    prefijo_up = _PREFIJO_UPPER.get(tipo_l)

    candidatos: list[str] = [
        # snake_case (formato histórico)
        f"{tipo_l}_{n}_{anio}",
        f"{tipo_l}_{numero}_{anio}",
    ]
    if prefijo_up:
        # upper-words (formato actual del corpus)
        numero_padded = numero.zfill(3) if len(numero) < 3 else numero
        candidatos.extend(
            [
                f"{prefijo_up} {n} DE {anio}",
                f"{prefijo_up} {numero} DE {anio}",
                f"{prefijo_up} {numero_padded} DE {anio}",
            ]
        )
    if tipo_l in ("t", "c", "su"):
        candidatos.append(f"sentencia_{n.lower()}_{anio}")
        # Ronda 19 (Bug CC, 30-jun-2026): el corpus actual usa el formato
        # upper-words "SENTENCIA T-121 DE 2015", "SENTENCIA SU-1023 DE 2001".
        # Antes solo se generaba snake_case → T-121/2015 (que SÍ está en el
        # corpus) se marcaba NORMA_INEXISTENTE y bajaba la confianza del
        # dictamen. Generamos también el formato upper-words del corpus.
        sala_up = tipo_l.upper()
        candidatos.extend(
            [
                f"SENTENCIA {sala_up}-{n} DE {anio}",
                f"SENTENCIA {sala_up}-{numero} DE {anio}",
                f"SENTENCIA {sala_up}{n} DE {anio}",
            ]
        )

    for c in candidatos:
        if c and c in normas:
            return c

    # Ronda 19 (Bug CC): coincidencia tolerante para sentencias. Cubre
    # variantes en la clave del corpus (con/sin guión entre sala y número).
    if tipo_l in ("t", "c", "su"):
        sala_up = tipo_l.upper()
        for k in normas.keys():
            if not k.startswith(f"SENTENCIA {sala_up}"):
                continue
            if f" DE {anio}" not in k:
                continue
            # Extraer el número entre "SENTENCIA {SALA}" y " DE "
            resto = k[len(f"SENTENCIA {sala_up}") :].lstrip("-").strip()
            cand_num = resto.split(" DE ")[0].strip().lstrip("0") or "0"
            if cand_num == n:
                return k

    # Coincidencia tolerante: clave que empieza por el prefijo, contiene
    # el número como token entre espacios, y termina/contiene " DE YYYY".
    # Resuelve casos con sufijo en la clave (p.ej. "ACUERDO 002 DE 2001 CSSFFMM").
    if prefijo_up:
        for k in normas.keys():
            if not k.startswith(f"{prefijo_up} "):
                continue
            if f" DE {anio}" not in k:
                continue
            # Extraer el número entre el prefijo y "DE"
            resto = k[len(prefijo_up) + 1 :]
            cand_num = resto.split(" DE ")[0].strip().lstrip("0") or "0"
            if cand_num == n:
                return k

    # Fallback final estricto en snake_case
    token_n = f"_{n}_"
    token_anio_end = f"_{anio}"
    for k in normas.keys():
        if token_n in k and k.endswith(token_anio_end):
            return k
    return None


def eps_de_las_clausulas(eps: str, guardadas) -> str:
    """El nombre con que están guardadas las cláusulas de esta entidad.

    La glosa puede traer «COMPENSAR» y las cláusulas estar guardadas como
    «COMPENSAR EPS» (Ronda 23). Lo usan el prompt, para dárselas a la IA, y el
    revisor de citas, para comprobarlas. Hasta el 07-10-2026 el revisor las
    buscaba por el nombre exacto: la IA citaba al pie de la letra una cláusula
    que el revisor no veía, y el escrito salía NO LISTO por una cita verdadera.
    """
    eps_q = (eps or "").upper().strip()
    guardadas = [g for g in guardadas if g]
    if eps_q in {g.upper() for g in guardadas}:
        return eps_q
    for guardada in guardadas:
        gu = guardada.upper()
        if gu in eps_q or (len(eps_q) >= 4 and eps_q in gu):
            return guardada
    return eps_q


class Clausula(NamedTuple):
    """Una cláusula del contrato tal como está en la base (ClausulaContrato)."""

    numero: str  # «Segunda (Valor)», «Octava, numeral 3», «QUINTA»
    texto: str  # texto_literal
    titulo: str = ""


def textos_de_las_clausulas(eps: Optional[str] = None) -> list[Clausula]:
    """Las cláusulas del contrato que están en la base.

    Si se pasa `eps`, solo las de esa entidad, con el mismo nombre que las
    busca el prompt (`eps_de_las_clausulas`); si no, las de TODOS los
    contratos. Lista vacía si no hay cláusulas o si la base falla.
    """
    try:
        from app.database import SessionLocal
        from app.models.db import ClausulaContrato

        db = SessionLocal()
        try:
            q = db.query(ClausulaContrato)
            if eps:
                guardadas = [r[0] for r in db.query(ClausulaContrato.eps).distinct().all()]
                q = q.filter(ClausulaContrato.eps == eps_de_las_clausulas(eps, guardadas))
            return [
                Clausula(
                    str(cl.numero_clausula or "").strip(),
                    cl.texto_literal,
                    str(cl.titulo or "").strip(),
                )
                for cl in q.all()
                if cl.texto_literal
            ]
        finally:
            db.close()
    except Exception:
        return []


# ── Comillas ─────────────────────────────────────────────────────────────────


class Comilla(NamedTuple):
    inicio: int  # donde abre (la comilla misma)
    fin: int  # después de la comilla que cierra
    contenido: str


_ABREN = "«“‘"
_CIERRAN = "»”’"
_SIGNOS_ANTES_DE_ABRIR = "([{:;,/«“‘—–-"
_SIGNOS_DESPUES_DE_CERRAR = ").,;:!?]}»”’/—–-"


def _es_apostrofo(texto: str, i: int) -> bool:
    """«D’ACOSTA»: la ’ entre dos letras no cierra ninguna cita."""
    return 0 < i < len(texto) - 1 and texto[i - 1].isalnum() and texto[i + 1].isalnum()


def _papel_de_la_recta(texto: str, i: int) -> str:
    """«abre», «cierra» o «?» para la comilla recta en i, por lo que la rodea."""
    antes = texto[i - 1] if i > 0 else " "
    despues = texto[i + 1] if i + 1 < len(texto) else " "
    puede_abrir = antes.isspace() or antes in _SIGNOS_ANTES_DE_ABRIR
    puede_cerrar = despues.isspace() or despues in _SIGNOS_DESPUES_DE_CERRAR
    if puede_abrir and not puede_cerrar:
        return "abre"
    if puede_cerrar and not puede_abrir:
        return "cierra"
    return "?"


@lru_cache(maxsize=64)
def _emparejar(texto: str) -> tuple[tuple[Comilla, ...], tuple[int, ...]]:
    """(citas de primer nivel, comillas sin pareja) del texto.

    Tercera ronda de la revisión adversarial (07-10-2026). La pareja se buscaba
    con un patrón: del mismo tipo, de 20 letras o más y sin comillas adentro.
    Quedaban sin ver la cita corta alterada («“SÍ EXONERA A AURORA”»), la de
    comillas que no casan («“…»», «“…"»), la recta con espacio adentro
    («" … "») y la que lleva un término entre comillas del mismo tipo
    («“… A LA “IPS” EL CIEN POR CIENTO…”»); y una pareja corta («OCTAVA,
    NUMERAL 3») se tomaba por una comilla suelta. Ahora se empareja como una
    pila: cada comilla que cierra cierra la última que quedó abierta, de
    cualquier tipo, y la recta (o la curva puesta al revés) abre o cierra
    según lo que la rodea. Las etiquetas HTML se saltan (sus atributos llevan
    comillas rectas).
    """
    pila: list[int] = []
    citas: list[Comilla] = []
    sueltas: list[int] = []
    i, largo = 0, len(texto)
    while i < largo:
        ch = texto[i]
        if ch == "<" and i + 1 < largo and (texto[i + 1].isalpha() or texto[i + 1] in "/!"):
            cierre = texto.find(">", i)
            if cierre > 0:
                i = cierre + 1
                continue
        # La curva puesta al revés («“…“», «”…”») se lee por lo que la rodea,
        # como la recta, cuando lo que la rodea no deja duda.
        if ch in "“”":
            papel = _papel_de_la_recta(texto, i)
            if ch == "“" and papel == "cierra" and pila:
                ch = "”"
            elif ch == "”" and papel == "abre":
                ch = "“"
        if ch in _ABREN:
            pila.append(i)
        elif ch in _CIERRAN or ch == '"':
            if ch == "’" and _es_apostrofo(texto, i):
                i += 1
                continue
            papel = "cierra" if ch != '"' else _papel_de_la_recta(texto, i)
            if papel == "?":
                papel = "cierra" if pila and texto[pila[-1]] == '"' else "abre"
            if papel == "abre":
                pila.append(i)
            elif pila:
                abre = pila.pop()
                if not pila:
                    citas.append(Comilla(abre, i + 1, texto[abre + 1 : i]))
            else:
                sueltas.append(i)
        i += 1
    sueltas.extend(pila)
    return tuple(sorted(citas)), tuple(sorted(sueltas))


def comillas_de(texto: str) -> list[Comilla]:
    """Cada cita entre comillas del texto, con su pareja, de cualquier largo.

    Las comillas metidas dentro de otra cita son parte de su contenido.
    """
    return list(_emparejar(texto or "")[0])


def hay_comillas_sueltas(texto: str, comillas: list[Comilla], desde: int, hasta: int) -> bool:
    """¿Queda en texto[desde:hasta] una comilla que no tiene pareja?

    Una comilla sin pareja dice que hay una cita que el emparejamiento no
    entendió: ahí no se da nada por bueno. `comillas` se recibe por
    compatibilidad; las sueltas las dice el mismo emparejamiento.
    """
    return any(desde <= i < hasta for i in _emparejar(texto or "")[1])


_CLAUSULA_EN_EL_TEXTO = re.compile(r"\bCL[ÁA]USULA\b", re.IGNORECASE)
_EMPIEZA_CON_CLAUSULA = re.compile(r"\s*CL[ÁA]USULA\b", re.IGNORECASE)
# Dónde termina la oración de una cita: un punto seguido de mayúscula o un
# salto de renglón. No el punto de «RES.», «ART.», «NO.», «LTDA.» ni el de una
# sigla («S.A.», «E.S.E.»), y no el salto que sigue a dos puntos: «ESTABLECE
# LO SIGUIENTE:» y la cita en el renglón de abajo son la misma oración (3.ª
# ronda: el salto se vuelve <br/> en el papel y la cita quedaba fuera).
_FIN_DE_ORACION_DE_LA_CITA = re.compile(
    r"(?<!\bRES)(?<!\bART)(?<!\bNO)(?<!\bDEC)(?<!\bNUM)(?<!\bLIT)(?<!\bINC)(?<!\bLTDA)"
    r"(?<!\bC[IÍ]A)\.(?=\s+[A-ZÁÉÍÓÚÑ«“\"(])|\n",
    re.IGNORECASE,
)
# Las palabras que puede haber entre una cita y la cláusula que la nombra
# DESPUÉS: «“…” (CLÁUSULA OCTAVA…)», «“…”, DICE LA CLÁUSULA OCTAVA».
_PALABRAS_HASTA_LA_CLAUSULA = 5


def _fines_de_la_oracion(texto: str, dentro) -> list[tuple[int, int]]:
    fines: list[tuple[int, int]] = []
    for f in _FIN_DE_ORACION_DE_LA_CITA.finditer(texto):
        p = f.start()
        if dentro(p):
            continue
        if texto[p] == "\n":
            if texto[:p].rstrip().endswith(":"):
                continue
        elif p >= 1 and texto[p - 1].isalpha() and (p == 1 or texto[p - 2] in " .(\n\t"):
            continue  # la sigla: «S.A.», «E.S.E.»
        fines.append((f.start(), f.end()))
    return fines


def citas_de_clausula(texto: str) -> list[tuple[Comilla, str]]:
    """(cita, lo que va antes en su oración) de cada cita que la oración le
    atribuye a una cláusula.

    Es lo que la limpieza de cláusulas transcritas puede dejar, y el revisor de
    citas tiene que verlo todo (revisión adversarial del 07-10-2026). Cuenta la
    cita que abre después de la palabra «CLÁUSULA» en la misma oración —«Y
    AGREGA “…”» también—, la que la nombra justo detrás («“…” (CLÁUSULA
    OCTAVA)») y la que trae la palabra adentro («EL CONTRATO DICE: “CLÁUSULA
    DÉCIMA. – PAGOS: …”»).
    """
    from bisect import bisect_right

    texto = texto or ""
    pares = comillas_de(texto)
    inicios = [c.inicio for c in pares]

    def _dentro(i: int) -> bool:
        k = bisect_right(inicios, i) - 1
        return k >= 0 and pares[k].inicio <= i < pares[k].fin

    fines = _fines_de_la_oracion(texto, _dentro)
    cortes = [f[0] for f in fines]

    def _oracion(i: int) -> tuple[int, int]:
        k = bisect_right(cortes, i)
        return (fines[k - 1][1] if k else 0), (cortes[k] if k < len(cortes) else len(texto))

    menciones = [m.start() for m in _CLAUSULA_EN_EL_TEXTO.finditer(texto) if not _dentro(m.start())]
    salida: list[tuple[Comilla, str]] = []
    for c in pares:
        ini, fin = _oracion(c.inicio)
        nombrada = any(ini <= m < c.inicio for m in menciones)
        if not nombrada:
            despues = [m for m in menciones if c.fin <= m < fin]
            nombrada = bool(despues) and (
                len(_PALABRA.findall(texto[c.fin : despues[0]])) <= _PALABRAS_HASTA_LA_CLAUSULA
            )
        if nombrada or _EMPIEZA_CON_CLAUSULA.match(c.contenido):
            salida.append((c, texto[ini : c.inicio]))
    return salida


# ── El número de una cláusula ────────────────────────────────────────────────

# Escrito en palabras o en cifras. «DÉCIMA PRIMERA» y «DECIMOPRIMERA» son la
# 11; «4.1.1» cuenta como la 4.
_ORDINALES = {
    "primera": 1,
    "primero": 1,
    "segunda": 2,
    "segundo": 2,
    "tercera": 3,
    "tercero": 3,
    "cuarta": 4,
    "cuarto": 4,
    "quinta": 5,
    "quinto": 5,
    "sexta": 6,
    "sexto": 6,
    "septima": 7,
    "septimo": 7,
    "octava": 8,
    "octavo": 8,
    "novena": 9,
    "noveno": 9,
    "decima": 10,
    "decimo": 10,
    "undecima": 11,
    "duodecima": 12,
    "vigesima": 20,
    "vigesimo": 20,
    "trigesima": 30,
    "trigesimo": 30,
}


# «CLÁUSULA VIII» (3.ª ronda).
_ROMANOS = {
    r: n
    for n, r in enumerate(
        "i ii iii iv v vi vii viii ix x xi xii xiii xiv xv xvi xvii xviii xix xx".split(), 1
    )
}


def _numero_de_clausula(palabras: list[str]) -> Optional[tuple[int, int]]:
    """(número, cuántas palabras ocupa) de un identificador ya normalizado."""
    if not palabras:
        return None
    p0 = palabras[0]
    if p0.isdecimal():
        try:
            return int(p0), 1
        except ValueError:  # pragma: no cover — isdecimal ya lo cuida
            return None
    if p0 in _ROMANOS:
        return _ROMANOS[p0], 1
    for prefijo in ("decimo", "decima", "vigesimo", "vigesima", "trigesimo", "trigesima"):
        unidad = p0[len(prefijo) :]
        # «DECIMOCTAVA»: la «o» de «octava» se funde con la del prefijo.
        unidad = unidad if unidad in _ORDINALES else "o" + unidad
        if p0.startswith(prefijo) and len(unidad) > 1 and _ORDINALES.get(unidad, 99) < 10:
            return _ORDINALES[prefijo] + _ORDINALES[unidad], 1
    base = _ORDINALES.get(p0)
    if base is None:
        return None
    if base in (10, 20, 30) and len(palabras) > 1 and _ORDINALES.get(palabras[1], 99) < 10:
        return base + _ORDINALES[palabras[1]], 2
    return base, 1


def _numero_de_la_clausula_guardada(numero: str) -> Optional[int]:
    """«Segunda (Valor)» → 2; «Vigésima Octava (Cláusula Penal)» → 28;
    «Otrosí 26, Cláusula 1 (Prórroga)» → 1; «Acuerdo Tarifario 2025» → None."""
    w = _normalizar(numero).split()
    n = _numero_de_clausula(w)
    if n is None and "clausula" in w:
        n = _numero_de_clausula(w[w.index("clausula") + 1 :])
    return n[0] if n else None


_NUMERO_LUEGO = ("n", "no", "nro", "num", "numero")


def numeros_de_clausula_citados(texto_antes_de_la_cita: str) -> set[int]:
    """Los números de cláusula que nombra la oración antes de las comillas.

    «LA CLÁUSULA OCTAVA, NUMERAL 3, EN CONCORDANCIA CON LA CLÁUSULA PRIMERA,
    ESTABLECE:» → {8, 1}; «CLÁUSULA N° 5» → {5}; «LA OCTAVA CLÁUSULA» → {8};
    «LA CLÁUSULA OCTAVA DICE «…» Y LA PRIMERA, PARÁGRAFO TERCERO,» → {8, 1}.
    Lo que va dentro de otra cita no cuenta: es texto de esa cláusula (3.ª
    ronda). Vacío si no nombra ninguno.
    """
    texto = texto_antes_de_la_cita or ""
    for c in reversed(comillas_de(texto)):
        texto = texto[: c.inicio] + " " + texto[c.fin :]
    w = _normalizar(texto).split()
    numeros: set[int] = set()
    vista = False
    for i, x in enumerate(w):
        if x in ("clausula", "clausulas"):
            vista = True
            resto = w[i + 1 :]
            while resto and resto[0] in _NUMERO_LUEGO:
                resto = resto[1:]
            n = _numero_de_clausula(resto)
            if n:
                numeros.add(n[0])
            # «LA OCTAVA CLÁUSULA», «LA DÉCIMA PRIMERA CLÁUSULA»
            for atras in (2, 1):
                if i >= atras and w[i - atras] not in _ROMANOS:
                    n = _numero_de_clausula(w[i - atras : i])
                    if n and n[1] == atras:
                        numeros.add(n[0])
                        break
        elif vista and x == "la" and i + 1 < len(w) and w[i + 1].endswith("a"):
            # «… Y LA PRIMERA, PARÁGRAFO TERCERO»: solo el ordinal femenino.
            n = _numero_de_clausula(w[i + 1 :])
            if n:
                numeros.add(n[0])
    return numeros


_SUBIDENTIFICADOR = ("paragrafo", "numeral", "literal", "inciso", "ordinal")


def _sin_encabezado(cita: str, clausula: Clausula, exigir_cuerpo: bool = True) -> tuple[str, str]:
    """La cita sin el encabezado de ESTA cláusula, si lo trae adentro.

    La IA suele copiar el encabezado dentro de las comillas («CLÁUSULA OCTAVA,
    NUMERAL 3: EL NO CUMPLIMIENTO…», «CLÁUSULA SEGUNDA - VALOR: …»), y la base
    puede guardar el texto sin él. Solo cuenta si la cita empieza con la palabra
    «CLÁUSULA» (2.ª ronda: «22 DÍAS HÁBILES…» y «2. EN CASO DE…» se tomaban por
    el número de otra cláusula). Devuelve («esta», cuerpo) si el encabezado es
    el de esta cláusula y lo que sigue está en ella; («otra», cita) si nombra
    otro número; («ninguno», cita) si no hay un encabezado que se pueda leer.
    Sin `exigir_cuerpo` no se mira que lo que sigue esté en la cláusula: es
    para decir qué cambió cuando el cambio cae en las primeras palabras.
    """
    palabras = list(_PALABRA.finditer(cita))
    w = _normalizadas(cita, palabras)
    if w[:1] != ["clausula"] or not _EMPIEZA_CON_CLAUSULA.match(cita):
        return "ninguno", cita
    i = 1
    while i < len(w) and w[i] in _NUMERO_LUEGO:
        i += 1
    leido = _numero_de_clausula(w[i:])
    if leido is None:
        return "ninguno", cita
    if leido[0] != _numero_de_la_clausula_guardada(clausula.numero):
        return "otra", cita
    h = i + leido[1]
    cortes = [h]
    # «, PARÁGRAFO TERCERO», «, NUMERAL 3», «LITERAL B»
    while h < len(w) - 1 and w[h] in _SUBIDENTIFICADOR:
        sub = _numero_de_clausula(w[h + 1 :])
        h += 1 + (sub[1] if sub else 1)
        cortes.append(h)
    # El resto del número de la base y su título («- VALOR», «PLAZO Y LUGAR DE
    # EJECUCIÓN»), en orden, o el título solo.
    resto_del_numero = _normalizar(clausula.numero).split()
    leido_base = _numero_de_clausula(resto_del_numero)
    resto_del_numero = resto_del_numero[leido_base[1] :] if leido_base else []
    titulo = _normalizar(clausula.titulo).split()
    base_de_cortes = list(cortes)
    for siguen in (resto_del_numero + titulo, titulo):
        for c0 in base_de_cortes:
            h, falta = c0, list(siguen)
            while falta and h < len(w) and w[h] == falta[0]:
                h, falta = h + 1, falta[1:]
                cortes.append(h)
    texto = f" {' '.join(_normalizar(clausula.texto).split())} "

    def _corte_valido(c: int) -> bool:
        if c >= len(palabras):
            return True
        if not re.search(r"[:.,\-–—]", cita[palabras[c - 1].end() : palabras[c].start()]):
            return False
        # Lo que sigue al corte está en la cláusula: es el cuerpo, no más encabezado.
        return not exigir_cuerpo or f" {' '.join(w[c : c + 4])} " in texto

    validos = sorted({c for c in cortes if _corte_valido(c)})
    if not validos:
        return "ninguno", cita
    h = validos[-1]
    return "esta", cita[palabras[h].start() :] if h < len(palabras) else ""


# ── Copias con cambios chicos (para los avisos) ──────────────────────────────


class _Alineacion(NamedTuple):
    coinciden: int  # palabras del trozo que están igual en el texto
    cambios: list  # [(i, j, a, b, adivinado)]: en la palabra i del trozo y j del texto


@lru_cache(maxsize=4096)
def _trios(palabras: tuple) -> dict:
    """Dónde está cada trío de palabras seguidas del texto (hasta 20 lugares)."""
    indice: dict = {}
    for j in range(len(palabras) - 2):
        lugares = indice.setdefault(palabras[j : j + 3], [])
        if len(lugares) < 20:
            lugares.append(j)
    return indice


def _alinear_hacia_adelante(p: list[str], s: list[str]) -> Optional[_Alineacion]:
    """`_alinear` leyendo de izquierda a derecha."""
    indice = _trios(tuple(s))

    def _salto(i: int, j: int) -> Optional[tuple[int, int, bool]]:
        resto = len(p) - i
        for total in range(1, 7):
            for a in range(min(total, 3) + 1):
                b = total - a
                n = min(3, resto - a)
                if b > 3 or n <= 0:
                    continue
                if p[i + a : i + a + n] == s[j + b : j + b + n]:
                    return a, b, False
        if resto <= 3:  # las últimas palabras del trozo no vuelven a coincidir
            if j >= len(s):
                return resto, 0, False  # el texto ya terminó: el escrito agrega
            return resto, min(resto, len(s) - j), True
        return None

    mejor: Optional[_Alineacion] = None
    for o in range(min(4, len(p) - 2)):  # el trozo puede empezar con un cambio
        for j0 in indice.get(tuple(p[o : o + 3]), []):
            cambios: list = []
            if o:
                b0 = min(o, j0)
                cambios.append((0, j0 - b0, o, b0, True))
            i, j = o + 3, j0 + 3
            while i < len(p) and len(cambios) <= 3:
                if j < len(s) and p[i] == s[j]:
                    i, j = i + 1, j + 1
                    continue
                salto = _salto(i, j)
                if salto is None:
                    break
                cambios.append((i, j, salto[0], salto[1], salto[2]))
                i, j = i + salto[0], j + salto[1]
            if i < len(p) or len(cambios) > 3:
                continue
            coinciden = len(p) - sum(c[2] for c in cambios)
            if cambios:
                minimo = 0.75 if len(p) < _PALABRAS_DE_UNA_COPIA_LARGA else 0.6
                if coinciden < max(_MIN_PALABRAS_QUE_COINCIDEN, minimo * len(p)):
                    continue
                # Todo adivinado (el comienzo y el final): no se sabe si es copia
                # (2.ª ronda, N22-2). Basta si es una sola palabra al comienzo o
                # al final y todo lo demás coincide.
                if all(c[4] for c in cambios) and not (
                    len(cambios) == 1 and cambios[0][2] <= 2 and coinciden >= max(8, 0.8 * len(p))
                ):
                    continue
            candidata = _Alineacion(coinciden, cambios)
            if mejor is None or (len(cambios), sum(c[4] for c in cambios)) < (
                len(mejor.cambios),
                sum(c[4] for c in mejor.cambios),
            ):
                mejor = candidata
                if not cambios:
                    return mejor
    return mejor


def _alinear(p: list[str], s: list[str]) -> Optional[_Alineacion]:
    """Alinea el trozo `p` con algún lugar del texto `s`, con cambios chicos.

    Palabras normalizadas. Un cambio chico es cambiar, quitar o agregar hasta
    tres palabras seguidas, después de las cuales todo vuelve a coincidir (o se
    acaba el trozo). Hasta tres cambios; al menos 5 palabras iguales, y el 60 %
    del trozo (75 % si es corto). Un cambio «adivinado» es uno en que no se
    sabe qué palabras del texto reemplaza (el comienzo o el final del trozo).
    Se lee hacia adelante y hacia atrás, para ver bien el cambio que cae en las
    primeras palabras. Devuelve la de menos cambios, o None.
    """
    if len(p) < 3:
        return None
    adelante = _alinear_hacia_adelante(p, s)
    if adelante is not None and not adelante.cambios:
        return adelante
    atras = _alinear_hacia_adelante(p[::-1], s[::-1])
    if atras is not None:
        atras = _Alineacion(
            atras.coinciden,
            sorted(
                (len(p) - i - a, len(s) - j - b, a, b, adv) for i, j, a, b, adv in atras.cambios
            ),
        )
    opciones = [x for x in (adelante, atras) if x is not None]
    if not opciones:
        return None
    return min(opciones, key=lambda x: (len(x.cambios), sum(c[4] for c in x.cambios)))


# ── La limpieza de cláusulas: ¿la cita es copia de una cláusula de la base? ──


# ── Cifras con su signo y negaciones que se salta un «…» ─────────────────────

# 3.ª ronda: al comparar se quitan los signos, así que «SOAT – 3%», «SOAT + 3%»
# y «SOAT 3%» eran la misma copia; y «($3.235.050)» estaba, como palabras
# enteras, al comienzo de «($3.235.050.000)». Las cifras se comparan aparte,
# con su signo, su «%» y enteras. El signo es el que va suelto delante de la
# cifra («– 3%», «(−15 %»); el guion de «IPS-001B-2022» no es signo.
_CIFRA = re.compile(
    r"(?P<signo>(?:(?<=[\s(\[:;,$])|^)[+\-–—−‐‑]\s*)?(?P<num>\d+(?:[.,]\d+)*)(?P<pct>\s*%)?"
)
_MILES = re.compile(r"\d{1,3}(?:[.,]\d{3})+")


def _cifras(texto: str) -> list[str]:
    """Las cifras del texto, en orden, con signo y «%»: «SOAT – 3%» → ['-3%']."""
    salida: list[str] = []
    for m in _CIFRA.finditer(texto or ""):
        num = m.group("num")
        num = re.sub(r"[.,]", "", num) if _MILES.fullmatch(num) else num.replace(",", ".")
        signo = (m.group("signo") or "").strip()
        salida.append(
            ("+" if signo == "+" else "-" if signo else "") + num + ("%" if m.group("pct") else "")
        )
    return salida


def _cifras_en_la_fuente(pedazo: str, original: str) -> Optional[list[list[str]]]:
    """Las cifras de cada lugar del texto real donde están las palabras del trozo.

    [] si las palabras no están; None si no se puede saber (el texto parte las
    palabras distinto). Cada lugar se lee con el signo que va delante de la
    primera cifra, la cifra entera al final y su «%».
    """
    pn = _normalizar(pedazo).split()
    if not pn:
        return []
    tokens, po = _preparado(original)
    unido = _unido(original)
    buscado = f" {' '.join(pn)} "
    if len(po) != len(tokens):
        return None if buscado in unido else []
    lugares: list[list[str]] = []
    desde = 0
    while (k := unido.find(buscado, desde)) >= 0:
        desde = k + 1
        i = unido[:k].count(" ")
        j = i + len(pn) - 1
        ini, fin = tokens[i].start(), tokens[j].end()
        signo = re.search(r"(?:^|[\s(\[:;,$])([+\-–—−‐‑])\s*$", original[max(0, ini - 4) : ini])
        if signo and pn[0][:1].isdigit():
            ini = ini - (len(original[max(0, ini - 4) : ini]) - signo.start(1))
        while fin < len(original) and (
            original[fin].isdigit()
            or (original[fin] in ".," and fin + 1 < len(original) and original[fin + 1].isdigit())
        ):
            fin += 1
        pct = re.match(r"\s*%", original[fin:])
        if pct:
            fin += pct.end()
        lugares.append(_cifras(original[ini:fin]))
    return lugares


def _cifra_distinta(pedazo: str, originales: list[str]) -> Optional[tuple[str, str, str]]:
    """(lo que dice el trozo, lo que dice el texto real, ese texto) si el trozo
    está con sus palabras en alguno de los textos y en ninguno con sus mismas
    cifras. None si no tiene cifras, si está igual o si no se puede saber."""
    cp = _cifras(pedazo)
    if not cp:
        return None
    primera: Optional[tuple[list[str], str]] = None
    for original in originales:
        lugares = _cifras_en_la_fuente(pedazo, original)
        if lugares is None:
            return None  # no se sabe: no se acusa
        if any(c == cp for c in lugares):
            return None
        if lugares and primera is None:
            primera = (lugares[0], original)
    if primera is None:
        return None
    for a, b in zip(cp, primera[0]):
        if a != b:
            return a, b, primera[1]
    return " ".join(cp), " ".join(primera[0]), primera[1]


def _cifra_legible(c: str) -> str:
    """'-3%' → '– 3%'; '3235050000' → '3.235.050.000'."""
    signo, resto = (
        ("– ", c[1:]) if c.startswith("-") else ("+ ", c[1:]) if c[:1] == "+" else ("", c)
    )
    num, pct = (resto[:-1], "%") if resto.endswith("%") else (resto, "")
    if num.isdigit() and len(num) > 3:
        num = f"{int(num):,}".replace(",", ".")
    return signo + num + pct


# Lo que un «…» no se puede saltar sin cambiar lo que dice el texto (3.ª ronda:
# «…EN LA PRESENTE CLÁUSULA… EXONERA A AURORA S.A.» se comía el «NO»).
_NEGACIONES = frozenset("no ni nunca jamas tampoco sin salvo excepto".split())


def _negacion_saltada(pedazos: list[str], textos_normalizados: list[str]) -> Optional[str]:
    """La negación que la cita se salta con puntos suspensivos.

    Los trozos se buscan en orden en un mismo texto. Si en alguno van seguidos
    sin saltarse una negación, None; si solo se leen saltándola, esa palabra.
    Se miran las dos palabras saltadas que van justo antes del trozo
    siguiente: son las que lo niegan («… PRESENTE CLÁUSULA [NO] EXONERA»). Un
    «NO» más atrás va en lo que se omitió entero.
    """
    pn = [_normalizar(p) for p in pedazos]
    pn = [p for p in pn if any(c.isalpha() for c in p)]
    if len(pn) < 2:
        return None
    saltada: Optional[str] = None
    for texto in textos_normalizados:
        relleno = f" {texto} "
        pos, completa, aqui = 0, True, None
        for k, p in enumerate(pn):
            idx = relleno.find(f" {p} ", pos)
            if idx < 0:
                completa = False
                break
            if k:
                hueco = relleno[pos:idx].split()
                aqui = aqui or next((x for x in hueco[-2:] if x in _NEGACIONES), None)
            pos = idx + len(p) + 1
        if completa:
            if aqui is None:
                return None
            saltada = saltada or aqui
    return saltada


# ── La limpieza de cláusulas: ¿la cita es copia de una cláusula de la base? ──


@lru_cache(maxsize=4096)
def _normalizado(texto: str) -> str:
    return " ".join(_normalizar(texto).split())


def _identificadores(clausulas: list[Clausula]) -> set[str]:
    """Cómo se nombra cada cláusula: «octava numeral 3», «acuerdo tarifario 2025»,
    «segunda», «valor», el título, y cada uno con «clausula» delante."""
    ids: set[str] = set()
    for c in clausulas:
        partes = [c.numero, re.sub(r"\([^)]*\)", " ", c.numero or ""), c.titulo]
        partes += re.findall(r"\(([^)]*)\)", c.numero or "")
        for x in partes:
            n = _normalizado(x or "")
            if n:
                ids |= {n, f"clausula {n}"}
    return ids


# Solo la referencia, sin texto copiado: «CLÁUSULA NOVENA DEL CONTRATO
# 12076-359-2025», «CLÁUSULA OCTAVA, NUMERAL 3».
_SOLO_LA_REFERENCIA_DE_LA_CLAUSULA = re.compile(
    r"\s*(?:LA\s+)?CL[ÁA]USULA\s+[\w°º.]+(?:\s+[\w°º.]+)?"
    r"(?:\s*,?\s*(?:PAR[ÁA]GRAFO|NUMERAL|LITERAL|INCISO)\s+[\w°º.]+)*"
    r"(?:\s*,?\s*DEL\s+(?:CONTRATO|OTROS[ÍI]|ACUERDO)(?:\s+(?:N[°º.O]*\s*)?[\w\-/.‑]+)?"
    r"(?:\s+DE\s+\d{4})?)?[\s.,;:]*",
    re.IGNORECASE,
)


def es_identificador_de_clausula(cita: str, clausulas: list[Clausula]) -> bool:
    """¿La cita es el nombre de una cláusula, no su texto?

    El prompt le pide a la IA «el identificador EXACTO que se muestra (ej.
    «Acuerdo Tarifario 2025», «Octava, numeral 3»)», y lo pone entre comillas
    (3.ª ronda: salía como cita falsa). También la referencia sola, aunque la
    cláusula no esté en la base: «CLÁUSULA NOVENA DEL CONTRATO 12076-359-2025»
    no copia ningún texto.
    """
    if _SOLO_LA_REFERENCIA_DE_LA_CLAUSULA.fullmatch(cita or ""):
        return True
    n = _normalizado(cita or "")
    return bool(n) and n in _identificadores(clausulas)


def _copia_exacta(cita: str, grupo: list[Clausula]) -> bool:
    """¿La cita copia al pie de la letra este grupo de renglones de una cláusula?

    Cada trozo con letras, entre puntos suspensivos, está entero —como palabras
    completas y con sus mismas cifras— en alguno de los renglones, y los trozos
    que van en un mismo renglón no se saltan una negación. El encabezado de la
    cláusula dentro de las comillas se quita si es el de ella.
    """
    cuerpo = cita
    for c in grupo:
        estado, sin = _sin_encabezado(cita, c)
        if estado == "esta":
            cuerpo = sin
            break
        if estado == "otra":
            return False
    renglones = [f" {_normalizado(c.texto)} " for c in grupo]
    pedazos = _pedazos_de_la_cita(cuerpo)
    alguno = False
    for pedazo in pedazos:
        pn = _normalizar(pedazo)
        if not any(c.isalpha() for c in pn):
            continue  # numeración suelta: «4.1.1.»
        alguno = True
        donde = [c.texto for c, r in zip(grupo, renglones) if f" {pn} " in r]
        if not donde or _cifra_distinta(pedazo, donde):
            return False
    return alguno and _negacion_saltada(pedazos, [r.strip() for r in renglones]) is None


def _grupos_de(clausulas: list[Clausula]) -> dict:
    """Los renglones de la base, juntos por número de cláusula (la Octava de
    AURORA está en varios); los que no tienen número legible, cada uno solo."""
    grupos: dict = {}
    for c in clausulas:
        n = _numero_de_la_clausula_guardada(c.numero)
        grupos.setdefault(n if n is not None else ("sin número", c.numero), []).append(c)
    return grupos


def cita_de_clausula_cargada(
    cita: str, clausulas: list[Clausula], numeros_citados: Optional[set[int]] = None
) -> bool:
    """¿La cita copia AL PIE DE LA LETRA una cláusula de la base?

    `clausulas` son las de la entidad (`textos_de_las_clausulas`);
    `numeros_citados`, los números de cláusula que nombra la oración
    (`numeros_de_clausula_citados`).

    Decisión de Yesid del 07-10-2026: la limpieza de cláusulas transcritas
    respeta las que están en la base. La IA las recibió del motor: no las
    inventó. Dos rondas de revisión adversarial el mismo día enseñaron que
    respetar también las copias «casi» exactas deja huecos: una cláusula real
    con el final cambiado, o con «SÍ EXONERA» donde dice «NO EXONERA», podía
    quedar en un escrito LISTO, porque el revisor de citas no ve todas las
    formas de escribir una cita. Por eso solo se respeta la copia exacta:
    - cada trozo entre puntos suspensivos con letras está entero, como
      palabras completas, en los renglones de UNA cláusula (la misma cláusula
      puede estar guardada en varios renglones: la Octava de AURORA);
    - con sus mismas cifras: «SOAT – 3%» no es «SOAT + 3%» (3.ª ronda);
    - sin saltarse con «…» un «NO» del texto (3.ª ronda);
    - el encabezado dentro de las comillas, si lo trae, es el de esa cláusula;
    - si la oración nombra números de cláusula, es uno de ellos: el texto de la
      octava presentado como la décima no cuenta.
    La copia casi exacta se borra como antes, y el aviso dice qué no coincide
    (`diferencia_con_la_base`).
    """
    if not cita or not clausulas:
        return False
    for llave, grupo in _grupos_de(clausulas).items():
        if numeros_citados and isinstance(llave, int) and llave not in numeros_citados:
            continue
        try:
            if _copia_exacta(cita, grupo):
                return True
        except Exception as e:  # noqa: BLE001 — sin poder decirlo, se limpia como antes
            logger.debug("[CITAS] no se pudo comparar la cita con la base: %s", e)
    return False


def diferencia_con_la_base(
    cita: str, clausulas: list[Clausula], numeros_citados: Optional[set[int]] = None
) -> Optional[str]:
    """Qué tiene de distinto una cita casi exacta frente a la cláusula de la base.

    «la cláusula SEGUNDA del contrato: al escrito le falta «LEGALES»». None si
    la cita no se parece lo bastante a ninguna (es inventada).
    """
    if not cita or not clausulas:
        return None
    try:
        # El texto exacto de otra cláusula que la que nombra la oración.
        if numeros_citados:
            for llave, grupo in _grupos_de(clausulas).items():
                if isinstance(llave, int) and llave not in numeros_citados:
                    if _copia_exacta(cita, grupo):
                        return (
                            f"el texto es el de la cláusula {grupo[0].numero} del contrato, "
                            "y la oración lo presenta como el de otra cláusula"
                        )
        cuerpo = cita
        if _EMPIEZA_CON_CLAUSULA.match(cita):
            for exigir in (True, False):
                hallado = False
                for c in clausulas:
                    estado, sin = _sin_encabezado(cita, c, exigir_cuerpo=exigir)
                    if estado == "esta":
                        cuerpo, hallado = sin, True
                        break
                if hallado:
                    break
        fuentes = [
            (
                f"la cláusula {c.numero} del contrato" if c.numero else "el contrato",
                "el contrato",
                c.texto,
            )
            for c in clausulas
        ]
        corpus = " ".join(_normalizado(c.texto) for c in clausulas)
        pedazos = _pedazos_de_la_cita(cuerpo)
        for pedazo in pedazos:
            pn = _normalizar(pedazo)
            if not any(ch.isalpha() for ch in pn):
                continue
            if f" {pn} " in f" {corpus} ":
                donde = [c for c in clausulas if f" {pn} " in f" {_normalizado(c.texto)} "]
                distinta = _cifra_distinta(pedazo, [c.texto for c in donde])
                if distinta:
                    nombre = fuentes[clausulas.index(donde[0])][0]
                    return (
                        f"{nombre}: el escrito dice «{_cifra_legible(distinta[0])}» donde la "
                        f"cláusula dice «{_cifra_legible(distinta[1])}»"
                    )
                continue
            o = _origen_de_la_cita(pedazo, corpus, lambda: fuentes, prefiere_contrato=True)
            if o is None:
                return None
            return f"{o.nombre}: {_describir_el_cambio(o, pedazo)}"
        for llave, grupo in _grupos_de(clausulas).items():
            negacion = _negacion_saltada(pedazos, [_normalizado(c.texto) for c in grupo])
            if negacion:
                return (
                    f"la cláusula {grupo[0].numero} del contrato: la cita se salta con puntos "
                    f"suspensivos el «{negacion.upper()}» que va en el texto"
                )
    except Exception as e:  # noqa: BLE001
        logger.debug("[CITAS] no se pudo describir la diferencia con la base: %s", e)
    return None


def _corpus_clausulas_contrato(eps: Optional[str] = None) -> str:
    """Construye un corpus normalizado con el texto literal de las
    clausulas extraidas del PDF del contrato firmado.

    Si se pasa `eps`, filtra solo las clausulas de esa EPS; si no, incluye
    TODAS las clausulas de TODOS los contratos. Lo segundo es mas permisivo
    (una cita del contrato de Compensar podria pasar como valida en una
    glosa de Sanitas) pero evita falsos positivos cuando el call site no
    conoce la EPS.

    Retorna string normalizado vacio si no hay clausulas o si la BD falla.
    """
    return " ".join(_normalizar(c.texto) for c in textos_de_las_clausulas(eps))


@lru_cache(maxsize=1)
def _nombres_de_las_normas() -> str:
    """Los nombres y títulos de las normas del corpus y de sus artículos,
    normalizados, separados por «|»."""
    try:
        from app.services.normativa_completa import _TODAS_LAS_NORMAS
    except Exception:  # noqa: BLE001
        return ""
    partes: list[str] = []
    for n in _TODAS_LAS_NORMAS.values():
        partes += [str(n.get("nombre") or ""), str(n.get("titulo") or "")]
        partes += [str((a or {}).get("titulo") or "") for a in (n.get("articulos") or {}).values()]
    return " | ".join(_normalizado(x) for x in partes if x)


def _cola_de_la_referencia_valida(m: "re.Match[str]") -> bool:
    """El paréntesis y el título que la referencia trae después de la norma son
    el nombre de una norma o el título de un artículo del corpus."""
    nombres = f" {_nombres_de_las_normas()} "
    grupos = m.groupdict()
    for grupo in ("nombre", "titulo"):
        valor = _normalizado(grupos.get(grupo) or "")
        if not valor or f" {valor} " in nombres:
            continue
        # Una sigla o un nombre corto entre paréntesis («(DUR SALUD)»): hasta
        # tres palabras no alcanzan para esconder una frase inventada.
        if grupo == "nombre" and len(valor.split()) <= 3:
            continue
        return False
    return True


def _pedazos_de_la_cita(cita: str) -> list[str]:
    """Los trozos que la cita copia, sin la referencia con que empieza.

    «LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA… SU PRESTACIÓN NO
    REQUIERE CONTRATO NI ORDEN PREVIA» son dos trozos del art. 168 de la Ley
    100 que en la ley no van seguidos: cada uno se busca por su lado. Las
    anotaciones de quien cita («(SUBRAYADO FUERA DE TEXTO)», «(SIC)», «ETC.» al
    final) se quitan sin partir: lo de antes y lo de después sigue pegado.
    """
    m = _PREFIJO_DE_REFERENCIA.match(cita)
    if m and not _cola_de_la_referencia_valida(m):
        m = _PREFIJO_DE_REFERENCIA_SIN_COLA.match(cita)
    sin_referencia = cita[m.end() :] if m else cita
    sin_anotaciones = _ANOTACIONES_DE_QUIEN_CITA.sub(" ", sin_referencia)
    return [p for p in _RE_PUNTOS_SUSPENSIVOS.split(sin_anotaciones) if _normalizar(p)]


def _pedazo_que_no_esta(
    pedazos: list[str], corpus: str, leido: str = "", *, entera: bool
) -> Optional[str]:
    """El primer trozo de la cita que no está en la norma ni en el contrato.

    `entera=False` es la huella de siempre, la que corre en cada pasada: de un
    trozo largo basta con el comienzo o un pedazo del medio. `entera=True` es
    la revisión final, con lo que la IA leyó: el trozo tiene que estar entero
    en la norma o el contrato, empezando en palabra completa («OPORTUNA» no está
    en «INOPORTUNA»), o ser transcripción de la glosa o los soportes. En la
    revisión final cuenta también el trozo corto con letras, como palabras
    enteras («<texto real>… SIN GLOSA»), salvo que sea una referencia suelta
    («… ART. 168»).
    """
    relleno = f" {corpus} "
    for pedazo in pedazos:
        pn = _normalizar(pedazo)
        corto = len(pn) < _MIN_LETRAS_DEL_PEDAZO or len(pn.split()) < _MIN_PALABRAS_DEL_PEDAZO
        if entera:
            if not any(c.isalpha() for c in pn) or _TROZO_DE_REFERENCIA.match(pedazo):
                continue
            if (f" {pn} " in relleno if corto else f" {pn}" in relleno) or _esta_en_lo_leido(
                pedazo, leido
            ):
                continue
            return pedazo
        if corto:
            continue
        if len(pn) >= 30:
            if pn[10 : min(len(pn) - 10, 80)] in corpus or pn[:60] in corpus:
                continue
        elif pn in corpus:
            continue
        return pedazo
    return None


def _cifras_o_negacion_distintas(pedazos: list[str], fuentes, evidencia: str) -> Optional[str]:
    """Lo que no coincide en una cita cuyas palabras sí están: una cifra con
    otro signo, otro «%» o recortada, o un «…» que se salta una negación.
    `fuentes` es la función que da [(nombre, clase, texto original)]. None si
    todo coincide o si no se puede saber."""
    con_cifras = [p for p in pedazos if _cifras(p)]
    if not con_cifras and len(pedazos) < 2:
        return None
    try:
        lista = list(fuentes())
        if evidencia:
            lista.append(("los soportes", "los soportes", evidencia))
        originales = [o for _n, _c, o in lista]
        for pedazo in con_cifras:
            distinta = _cifra_distinta(pedazo, originales)
            if distinta:
                nombre = next(n for n, _c, o in lista if o is distinta[2])
                return (
                    f"La cita dice «{_cifra_legible(distinta[0])}» donde {nombre} dice "
                    f"«{_cifra_legible(distinta[1])}»"
                )
        negacion = _negacion_saltada(pedazos, [_normalizado(o) for o in originales])
        if negacion:
            return (
                "La cita se salta con puntos suspensivos el "
                f"«{negacion.upper()}» que va en el texto real, y dice lo contrario"
            )
    except Exception as e:  # noqa: BLE001 — sin poder decirlo, no se acusa
        logger.debug("[CITAS] cifras de la cita no comparadas: %s", e)
    return None


def _de_otra_clausula(cita: str, antes: Optional[str], clausulas_de_la_base) -> Optional[str]:
    """Si la cita copia una cláusula de la base distinta de la que nombra su
    oración, qué cláusula es (3.ª ronda: con el contrato entre los soportes,
    «LA CLÁUSULA DÉCIMA QUINTA ESTABLECE: «<texto de la octava>»» pasaba).
    `clausulas_de_la_base` es la función que las da."""
    if not antes:
        return None
    try:
        numeros = numeros_de_clausula_citados(antes)
        if not numeros:
            return None
        base = clausulas_de_la_base()
        if not base or cita_de_clausula_cargada(cita, base, numeros):
            return None
        if not cita_de_clausula_cargada(cita, base, None):
            return None
        dif = diferencia_con_la_base(cita, base, numeros)
        return f"La cita no es de la cláusula que nombra la oración: {dif}" if dif else None
    except Exception as e:  # noqa: BLE001 — sin poder decirlo, no se acusa
        logger.debug("[CITAS] número de la cláusula no comparado: %s", e)
        return None


def _fuentes_del_corpus(normas: dict, eps: Optional[str]) -> list[tuple[str, str, str]]:
    """(nombre, «la norma» o «el contrato», texto original) de lo que hay en el corpus.

    Es lo mismo que se compara, pero con su nombre y sus tildes, para que el
    aviso pueda decir qué dice el texto real donde la cita se aparta.
    """
    fuentes: list[tuple[str, str, str]] = []
    for clave, n in normas.items():
        de = "del" if str(clave).upper().startswith(("DEC", "ACU")) else "de la"
        for num, articulo in (n.get("articulos") or {}).items():
            texto = (articulo or {}).get("texto") or ""
            if texto:
                fuentes.append((f"el art. {num} {de} {clave}", "la norma", texto))
        for campo in ("texto", "ratio_literal", "extracto_judicial"):
            if n.get(campo):
                fuentes.append((str(clave), "la norma", str(n[campo])))
    for c in textos_de_las_clausulas(eps):
        nombre = f"la cláusula {c.numero} del contrato" if c.numero else "el contrato"
        fuentes.append((nombre, "el contrato", c.texto))
    try:
        from app.services.anexos_soportes import textos_literales_del_anexo

        fuentes += [
            ("el Anexo Técnico 1 de la Resolución 1885 de 2024", "la norma", x)
            for x in textos_literales_del_anexo()
        ]
    except Exception:  # noqa: BLE001 — sin el anexo, el aviso no lo nombra
        pass  # adorno: sin el anexo, el aviso no lo nombra como fuente
    return fuentes


def _donde_se_aparta(
    pedazo: str, corpus: str, fuentes, prefiere_contrato: bool = False
) -> Optional[str]:
    """`_donde_se_aparta_la_cita`, sin que una falla tumbe la revisión: sin la
    explicación, el aviso queda como siempre."""
    try:
        return _donde_se_aparta_la_cita(pedazo, corpus, fuentes, prefiere_contrato)
    except Exception as e:  # noqa: BLE001
        logger.debug("[CITAS] no se pudo explicar dónde se aparta la cita: %s", e)
        return None


class _Origen(NamedTuple):
    """De dónde salió un trozo de cita y dónde se aparta (`_origen_de_la_cita`)."""

    nombre: str  # «el art. 87 del DECRETO 2423 DE 1996», «la cláusula SEGUNDA del contrato»
    clase: str  # «la norma» o «el contrato»
    original: str  # el texto real, con sus tildes
    tokens: list  # sus palabras (re.Match), para recortarlo
    po: list[str]  # sus palabras normalizadas
    j: int  # la palabra del texto real donde la cita se aparta
    palabras: list  # las palabras de la cita (re.Match)
    norm: list[str]  # las palabras de la cita, normalizadas
    k: int  # cuántas palabras del comienzo de la cita coinciden
    cambio: Optional[tuple]  # (palabras de la cita, del texto, adivinado) que cambian
    otros_cambios: int  # cuántos cambios más hay después del primero


def _cuanto_coincide(norm: list[str], corpus: str) -> int:
    """Cuántas palabras del comienzo del trozo están seguidas en el corpus."""
    relleno = f" {corpus} "
    abajo, arriba = 0, len(norm)
    while abajo < arriba:
        medio = (abajo + arriba + 1) // 2
        if f" {' '.join(norm[:medio])} " in relleno:
            abajo = medio
        else:
            arriba = medio - 1
    return abajo


def _junta_cifra(texto: str, t1: "re.Match[str]", t2: "re.Match[str]") -> bool:
    """¿Las palabras t1 y t2 son partes de una misma cifra («3.235.050.000»)?"""
    return (
        t1.group(0).isdigit()
        and t2.group(0).isdigit()
        and texto[t1.end() : t2.start()] in (".", ",")
    )


def _al_comienzo_de_la_cifra(texto: str, tokens: list, k: int) -> int:
    """Si la palabra k está en medio de una cifra, la palabra donde la cifra empieza."""
    while 0 < k < len(tokens) and _junta_cifra(texto, tokens[k - 1], tokens[k]):
        k -= 1
    return k


def _recorte(texto: str, tokens: list, a: int, b: int, cifra_entera: bool = True) -> str:
    """Las palabras a..b-1 del texto, con sus signos; las cifras, enteras.

    Revisión adversarial del 07-10-2026: partida en los puntos de mil, la cifra
    salía «…($3.235», el escrito dice «000» donde el contrato dice «050»; y el
    paréntesis quedaba abierto («TREINTA (30»).
    """
    if not tokens or a >= b:
        return ""
    if cifra_entera:
        while b < len(tokens) and _junta_cifra(texto, tokens[b - 1], tokens[b]):
            b += 1
    ini = tokens[a].start()
    if cifra_entera and ini and texto[:ini].rstrip(" ").endswith("$"):
        ini = texto[:ini].rstrip(" ").rfind("$")
    fin = tokens[b - 1].end()
    if texto.count("(", ini, fin) > texto.count(")", ini, fin):
        cierra = texto.find(")", fin)
        if 0 <= cierra <= fin + 3:
            fin = cierra + 1
    return " ".join(texto[ini:fin].split())


@lru_cache(maxsize=2048)
def _unido(original: str) -> str:
    """Las palabras normalizadas del texto real, entre espacios, para buscar."""
    return f" {' '.join(_preparado(original)[1])} "


@lru_cache(maxsize=2048)
def _preparado(original: str) -> tuple:
    """(palabras con su lugar, palabras normalizadas) de un texto real, una vez."""
    tokens = list(_PALABRA.finditer(original))
    return tokens, _normalizar(original).split()


def _origen_de_la_cita(
    pedazo: str, corpus: str, fuentes, prefiere_contrato: bool = False
) -> Optional[_Origen]:
    """Qué texto real copia el trozo de cita, aunque no al pie de la letra.

    Se sabe solo cuando: o todo el trozo se alinea con un texto real con
    cambios chicos (`_alinear`), o lo copiado es largo y el final es otro (el
    art. 5 de la Res. 2284 con «DOCUMENTACIÓN ADICIONAL…»). Un comienzo de cajón
    («EL SISTEMA GENERAL DE SEGURIDAD SOCIAL EN SALUD…») no dice de dónde salió
    la cita: None. Una referencia («ARTÍCULO 2.5.3.4.3.3 DEL DECRETO…») tampoco:
    el art. 5 de la Res. 2284 la trae adentro, y el aviso culpaba a esa
    resolución. `fuentes` es una función que devuelve [(nombre, clase, texto
    original)]: solo se arma si hace falta. Con `prefiere_contrato` (la cita es
    de una cláusula), si el mismo texto está en una cláusula y en una ley, se
    nombra la cláusula.
    """
    palabras = list(_PALABRA.finditer(pedazo))
    norm = _normalizadas(pedazo, palabras)
    if not palabras or any(" " in p or not p for p in norm) or norm[0] in ("articulo", "art"):
        return None
    preferida = (
        (lambda lugar: lugar[1] == "el contrato")
        if prefiere_contrato
        else (lambda lugar: "art." in lugar[0])
    )
    mis_trios = {tuple(norm[i : i + 3]) for i in range(len(norm) - 2)}
    # 1) Una copia con cambios chicos: todo el trozo se alinea con un texto real.
    alineados: list = []
    for nombre, clase, original in fuentes():
        tokens, po = _preparado(original)
        if len(po) != len(tokens):
            continue  # una letra rara partió distinto las palabras: no se sabe dónde va
        if not mis_trios & _trios(tuple(po)).keys():
            continue
        al = _alinear(norm, po)
        if al is not None and al.cambios:
            alineados.append((nombre, clase, original, tokens, po, al))
    if alineados:
        menos = min(len(x[5].cambios) for x in alineados)
        alineados = [x for x in alineados if len(x[5].cambios) == menos]
        nombre, clase, original, tokens, po, al = next(
            (x for x in alineados if preferida(x)), alineados[0]
        )
        i, j, a, b, adivinado = al.cambios[0]
        return _Origen(
            nombre,
            clase,
            original,
            tokens,
            po,
            j,
            palabras,
            norm,
            i,
            (a, b, adivinado),
            len(al.cambios) - 1,
        )
    # 2) Una copia larga a la que le cambiaron el final.
    k = _cuanto_coincide(norm, corpus)
    coincide = " ".join(norm[:k])
    if (
        k >= len(norm)
        or k < _PALABRAS_DE_UNA_COPIA_LARGA
        or len(coincide) < _MIN_LETRAS_QUE_COINCIDEN
    ):
        return None
    lugares: list[tuple[str, str, str, list, list[str], int]] = []
    for nombre, clase, original in fuentes():
        tokens, po = _preparado(original)
        if len(po) != len(tokens):
            continue
        relleno = f" {' '.join(po)} "
        desde = 0
        while (i := relleno.find(f" {coincide} ", desde)) >= 0:
            desde = i + 1
            lugares.append((nombre, clase, original, tokens, po, len(relleno[:i].split()) + k))
    # Si está en varios textos y cada uno sigue distinto, no se sabe cuál copió.
    if not lugares or len({" ".join(lugar[4][lugar[5] : lugar[5] + 3]) for lugar in lugares}) != 1:
        return None
    nombre, clase, original, tokens, po, j = next(
        (lugar for lugar in lugares if preferida(lugar)), lugares[0]
    )
    return _Origen(nombre, clase, original, tokens, po, j, palabras, norm, k, None, 0)


def _describir_el_cambio(o: _Origen, pedazo: str) -> str:
    """El cambio de la cita frente al texto real, en palabras del auditor."""
    clase = o.clase
    mayusculas = not any(c.islower() for c in pedazo)
    # Si se aparta en medio de una cifra, se muestra la cifra entera.
    k = _al_comienzo_de_la_cifra(pedazo, o.palabras, o.k)
    d = o.k - k
    j = o.j - d

    def del_texto(a: int, b: int) -> str:
        t = _recorte(o.original, o.tokens, a, b)
        return t.upper() if mayusculas else t

    inicio_hasta = _al_comienzo_de_la_cifra(pedazo, o.palabras, max(0, k - 8))
    hasta = ("…" if inicio_hasta > 0 else "") + _recorte(
        pedazo, o.palabras, inicio_hasta, k, cifra_entera=False
    )
    if o.cambio:
        a, b, adivinado = o.cambio[0] + d, o.cambio[1] + d, o.cambio[2]
        escrito = _recorte(pedazo, o.palabras, k, k + a)
        if adivinado and not (a == b == 1 + d):
            # No se sabe qué palabras del texto real reemplaza: solo se dice
            # cuáles no están (2.ª ronda: «LOS PRESTADORES» donde dice «LAS
            # ENTIDADES RESPONSABLES DEL PAGO» salía «donde dice DEL PAGO»).
            que = f"«{escrito}» no está así en {clase}"
        elif a and b:
            que = f"el escrito dice «{escrito}» donde {clase} dice «{del_texto(j, j + b)}»"
        elif b:
            que = f"al escrito le falta «{del_texto(j, j + b)}»"
        else:
            que = f"el escrito agrega «{escrito}», que no está en {clase}"
        donde = "al comienzo, " if k == 0 else f"después de «{hasta}», "
        mas = (
            f" Y hay {o.otros_cambios} cambio{'s' if o.otros_cambios > 1 else ''} más."
            if o.otros_cambios
            else ""
        )
        return f"{donde}{que}.{mas}"
    n, npo = len(o.norm), len(o.po)
    escrito = _recorte(pedazo, o.palabras, k, min(k + 8, n)) + ("…" if k + 8 < n else "")
    real = del_texto(j, min(j + 8, npo)) + ("…" if j + 8 < npo else "") if j < npo else ""
    return f"coincide hasta «{hasta}»; de ahí en adelante el escrito dice «{escrito}»" + (
        f" y {clase} dice «{real}»." if real else f", pero en {clase} el texto termina ahí."
    )


def _donde_se_aparta_la_cita(
    pedazo: str, corpus: str, fuentes, prefiere_contrato: bool = False
) -> Optional[str]:
    """Dónde se aparta la cita del texto real que copia, y qué dice ahí ese texto.

    07-10-2026 (segunda repetición de las glosas grabadas). El aviso decía
    «puede ser una cita inventada» también de las citas casi literales: el
    art. 87 del Decreto 2423 con «UNA» donde la norma dice «ALGUNA», la
    cláusula segunda del Dispensario sin la palabra «LEGALES». El auditor
    tenía que ir a buscar la norma para saber qué cambiar. Sin origen claro
    (`_origen_de_la_cita`), None: queda el aviso de cita inventada.
    """
    o = _origen_de_la_cita(pedazo, corpus, fuentes, prefiere_contrato)
    if o is None:
        return None
    if o.cambio:
        return (
            f"La cita copia {o.nombre}, pero no al pie de la letra: "
            f"{_describir_el_cambio(o, pedazo)} Una cita entre comillas se copia igual; así "
            "radicada, la entidad compara con el texto y desestima la defensa."
        )
    return (
        f"La cita {_describir_el_cambio(o, pedazo).replace('coincide hasta', 'coincide con ' + o.nombre + ' hasta', 1)}"
        " Así radicada, la entidad compara con el texto y desestima la defensa."
    )


def _desde_donde_no_esta(pedazo: str, corpus: str) -> str:
    """Qué parte del trozo no está en la norma ni en el contrato, para el aviso.

    Revisión adversarial del 07-10-2026: el aviso de respaldo mostraba las
    últimas 160 letras del trozo y decía que no estaban en la norma, cuando
    muchas veces sí estaban —el cambio estaba al comienzo— y además partía
    números («122 DE 2007» por «LEY 1122 DE 2007»). Ahora dice desde dónde.
    """
    palabras = list(_PALABRA.finditer(pedazo))
    if not palabras:
        return f"«{' '.join(pedazo.split())[:160]}» no está así en ese texto"
    norm = [_normalizar(m.group(0)) for m in palabras]
    k = _al_comienzo_de_la_cifra(pedazo, palabras, _cuanto_coincide(norm, corpus))
    fin = min(k + 12, len(palabras))
    desde = _recorte(pedazo, palabras, k, fin) + ("…" if fin < len(palabras) else "")
    if 3 <= k < len(palabras):
        hasta = _recorte(pedazo, palabras, max(0, k - 6), k, cifra_entera=False)
        return (
            f"coincide con el texto real solo hasta «…{hasta}»; desde «{desde}» ya no está "
            "así en ese texto"
        )
    fin = min(12, len(palabras))
    return (
        f"«{_recorte(pedazo, palabras, 0, fin)}{'…' if fin < len(palabras) else ''}» "
        "no está así en ese texto"
    )


# «CUPS 348240», «código CUPS: 871121», «CUPS890201». Se piden 6 dígitos, que
# es como son los CUPS del Ministerio; con menos se confundiría con valores.
PAT_CUPS = re.compile(
    r"\bCUPS\s*:?\s*(?=[A-Za-z0-9\-]*\d)([A-Za-z0-9][A-Za-z0-9\-]{2,11})\b",
    re.IGNORECASE,
)
_PAT_ANIO_MANUAL = re.compile(r"^(?:19|20)\d{2}$")
# 14-10-2026 (batería b5dd0fd1, L03): con el sufijo «-N» de la casa
# (FMQ0899-1, FMQ0178-5). Sin él, el código caía en «codigo de otro sistema», el
# segundo intento le ordenaba a la IA escribir esa etiqueta falsa y la red de
# CUPS ya no lo podía arreglar, porque la frase no llevaba la palabra CUPS. Los
# CUM («1982214-2») siguen fuera: empiezan por número.
_FORMA_INSTITUCIONAL_HUS = re.compile(
    r"^(?:FMQ|FMO|AGMO|S|M)\d{2,6}[A-Z]?\d{0,2}(?:-\d{1,2})?$", re.IGNORECASE
)
_FORMA_CUM = re.compile(r"^\d{4,9}-\d{1,3}$")
_FORMA_CUPS = re.compile(r"^[0-9A-Z]{6}(?:[A-Z]\d{0,2}|-\d{2})?$", re.IGNORECASE)


# Los números que una glosa trae con su nombre y que la IA a veces llama «CUPS».
_NUMERO_CON_NOMBRE = (
    ("la", r"RESOLUCI[ÓO]N", "Resolución"),
    ("el", r"DECRETO", "Decreto"),
    ("la", r"LEY", "Ley"),
    ("la", r"CIRCULAR", "Circular"),
    ("el", r"ACUERDO", "Acuerdo"),
    ("la", r"AUTORIZACI[ÓO]N", "autorización"),
    ("la", r"FACTURA", "factura"),
    ("el", r"CONTRATO", "contrato"),
    ("el", r"RADICADO", "radicado"),
    ("la", r"ORDEN", "orden"),
)


def _lo_que_es_en_la_glosa(numero: str, glosa: Optional[str]) -> str:
    """«la Resolución 2641 de 2024», «la autorización 15695699»: cómo llama la glosa
    a ese número, o "" si no lo trae con un nombre conocido. No adivina."""
    if not numero or not glosa:
        return ""
    for articulo, patron, nombre in _NUMERO_CON_NOMBRE:
        m = re.search(
            rf"\b{patron}\s+(?:N(?:[°ºO]|RO|[UÚ]M(?:ERO)?)?\.?\s*)?{re.escape(numero)}\b"
            r"(?:\s+DE(?:L)?\s+((?:19|20)\d{2}))?",
            glosa,
            re.IGNORECASE,
        )
        if m:
            return f"{articulo} {nombre} {numero}" + (f" de {m.group(1)}" if m.group(1) else "")
    return ""


def _verificar_cups(texto: str, issues: list[dict], evidencia: Optional[str] = None) -> None:
    """Marca los CUPS que el dictamen cita y no existen en el catálogo.

    Caso real 19-08-2026, factura HUS468334: el dictamen decía «Servicio
    objetado: RADIOGRAFÍA DE RODILLA CUPS 348240» y ese código NO EXISTE. El
    verificador revisaba resoluciones, decretos, leyes y sentencias — pero
    ningún CUPS —, así que el documento salía sellado con «11 citas contra
    corpus · 0 hallazgos» llevando un código inventado.

    Un CUPS es de lo primero que la EPS cruza contra su sistema. Uno inventado
    en un documento radicado tumba la defensa entera, aunque el argumento
    jurídico sea correcto.

    13-10-2026 (batería 9c39ebc3, N12-2): el CUPS que la entidad escribió en
    el renglón de su propia glosa existe para ella, aunque la tabla del motor
    no lo traiga (el 895100). `evidencia` trae el texto de la glosa; de ahí sale
    ese código, y solo ese (`cups_que_escribio_la_entidad`).
    """
    try:
        from app.services.cups_soat_service import buscar_cups, descripcion_cups
    except Exception:  # pragma: no cover - sin catálogo no se inventa un fallo
        return
    try:
        from app.utils.parsers_glosa import cups_que_escribio_la_entidad

        del_renglon = cups_que_escribio_la_entidad(evidencia or "")
    except Exception:  # pragma: no cover - sin el renglón, se revisa como siempre
        del_renglon = ""

    revisados: set[str] = set()
    for cups in PAT_CUPS.findall(texto or ""):
        if cups in revisados:
            continue
        revisados.add(cups)
        if del_renglon and cups.upper() == del_renglon:
            continue
        try:
            existe = bool(descripcion_cups(cups)) or bool(buscar_cups(cups, limite=1))
        except Exception:  # pragma: no cover
            continue  # adorno: si el catálogo no responde, ese CUPS no se marca: no se acusa sin poder mirar
        if existe:
            continue
        if _PAT_ANIO_MANUAL.match(cups):
            continue
        etiqueta = None
        if _FORMA_INSTITUCIONAL_HUS.match(cups):
            etiqueta = "codigo institucional del HUS"
        elif _FORMA_CUM.match(cups):
            etiqueta = "CUM (medicamento)"
        elif not _FORMA_CUPS.match(cups):
            # 11-11-2026 (batería masiva; nueve escritos de la tanda 1 y dos de la
            # 2). La etiqueta era «codigo de otro sistema» y el segundo intento le
            # mandaba a la IA escribirla. Salió «PROCEDIMIENTO FACTURADO CON CÓDIGO
            # DE OTRO SISTEMA 2641» (M134: el 2641 es la Resolución 2641 de 2024
            # que nombra la glosa) y «LA AUTORIZACIÓN N.º 15695699… ESE CÓDIGO DE
            # OTRO SISTEMA» (M193). El motor no sabe de qué sistema es: ya no
            # inventa un nombre. Si la glosa dice qué es ese número, lo dice; si
            # no, manda quitarle la palabra CUPS.
            lo_que_es = _lo_que_es_en_la_glosa(cups, evidencia)
            issues.append(
                {
                    "tipo": "CODIGO_NO_ES_CUPS",
                    "severidad": "ALTA",
                    "cita": f"CUPS {cups}",
                    "detalle": (
                        f"El dictamen llama CUPS al número {cups}, que no es un CUPS"
                        + (
                            f": en la glosa es {lo_que_es}"
                            if lo_que_es
                            else " (un CUPS tiene seis caracteres)"
                        )
                        + ". La EPS cruza los CUPS contra su sistema, no lo encuentra y "
                        "ratifica la glosa completa."
                    ),
                    "sugerencia": (
                        "Quite la palabra CUPS de ese número"
                        + (
                            f" y llámelo por lo que es: {lo_que_es}."
                            if lo_que_es
                            else ". Si no sabe qué es, no lo escriba: no le ponga un nombre "
                            "que la glosa no trae."
                        )
                    ),
                }
            )
            continue
        if etiqueta:
            issues.append(
                {
                    "tipo": "CODIGO_NO_ES_CUPS",
                    "severidad": "ALTA",
                    "cita": f"CUPS {cups}",
                    "detalle": (
                        f"El dictamen llama CUPS al codigo {cups}, que es un {etiqueta}. "
                        "El codigo puede ser el correcto de la factura, pero la etiqueta "
                        "no: la EPS cruza los CUPS contra su sistema, no lo encuentra y "
                        "ratifica la glosa completa."
                    ),
                    "sugerencia": (
                        f"Deje el codigo tal cual y cambie la palabra: escriba "
                        f"«{etiqueta} {cups}» en vez de «CUPS {cups}»."
                    ),
                }
            )
            continue
        issues.append(
            {
                "tipo": "CUPS_INEXISTENTE",
                "severidad": "ALTA",
                "cita": f"CUPS {cups}",
                "detalle": (
                    f"El código CUPS {cups} no existe en el catálogo oficial. La EPS "
                    "cruza los CUPS contra su sistema: un código inventado tumba la "
                    "defensa completa, así el argumento jurídico esté bien."
                ),
                "sugerencia": (
                    "Busque el CUPS real del servicio en «Consulta Normativa» y "
                    "corríjalo, o quite la mención del código y deje solo el nombre "
                    "del procedimiento."
                ),
            }
        )


def _falta_del_corpus(tipo_label: str, numero: str, anio) -> dict:
    """Qué decir de una norma que el corpus no tiene. Son DOS casos distintos.

    27-08-2026 — El dictamen GL-135 citó la Resolución 839 de 2017 y esto la
    marcaba «NO EXISTE» en severidad ALTA. Verificada contra el normograma
    oficial de la Supersalud, esa resolución EXISTE: es conjunta de MinSalud y
    MinCultura y modifica justamente la Res. 1995 de 1999 que el mismo dictamen
    cita. El sello le estaba diciendo al auditor que una norma buena era
    inventada — el error contrario al que este revisor existe para evitar, y el
    que más rápido le quita credibilidad al sello.

    Pero no todo es igual. Hay citas que SÍ se pueden dar por falsas sin
    consultar nada, y la más clara es una norma con **fecha futura**: no puede
    existir una resolución de un año que todavía no llega. Esa sigue en ALTA.

    El resto —una norma plausible que el corpus no trae— es «no la tengo», que
    no es lo mismo que «no existe»: el corpus carga las normas de uso diario,
    no las miles que hay.
    """
    try:
        anio_num = int(str(anio)[:4])
    except (TypeError, ValueError):
        anio_num = 0
    anio_actual = ahora_utc().year  # del reloj, no escrito a mano: en enero cambiaría solo

    if anio_num > anio_actual:
        return {
            "tipo": "NORMA_INEXISTENTE",
            "severidad": "ALTA",
            "cita": f"{tipo_label} {numero} de {anio}",
            "detalle": (
                f"{tipo_label} {numero} de {anio} no puede existir: está fechada en "
                f"{anio_num} y estamos en {anio_actual}. Es una cita inventada."
            ),
            "sugerencia": "Quite la cita o reemplácela por la norma que de verdad aplica.",
        }

    return {
        "tipo": "NORMA_SIN_VERIFICAR",
        "severidad": "MEDIA",
        "cita": f"{tipo_label} {numero} de {anio}",
        "detalle": (
            f"{tipo_label} {numero} de {anio} no está cargada en el corpus del motor, "
            "así que aquí no se pudo comprobar. Esto NO quiere decir que no exista: "
            "el corpus solo trae las normas de uso diario. Confírmela usted antes de "
            "radicar."
        ),
        "sugerencia": (
            "Búsquela en el normograma de la Supersalud o en la página del Ministerio. "
            "Si es correcta y se va a usar seguido, pídame cargarla al corpus para que "
            "quede verificada de aquí en adelante."
        ),
    }


def _estado_del_corpus() -> dict:
    """Cuánto del corpus está contrastado contra fuente oficial.

    Se cuentan solo las normas que guardan el TEXTO de algún artículo, que son
    las que se pueden citar entre comillas y por tanto las que hay que haber
    verificado. Una norma que solo tiene nombre y título no se cita literal.
    """
    try:
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        verificadas = sin_verificar = 0
        for norma in _TODAS_LAS_NORMAS.values():
            arts = norma.get("articulos") or {}
            if not any(isinstance(d, dict) and d.get("texto") for d in arts.values()):
                continue
            if norma.get("verificada"):
                verificadas += 1
            else:
                sin_verificar += 1
        return {
            "normas_verificadas": verificadas,
            "normas_sin_verificar": sin_verificar,
            "leyenda": (
                f"{verificadas} normas contrastadas contra fuente oficial"
                + (
                    f" · {sin_verificar} SIN CONTRASTAR"
                    if sin_verificar
                    else " · ninguna sin contrastar"
                )
            ),
        }
    except Exception:  # pragma: no cover - sin corpus no se promete nada
        return {"normas_verificadas": 0, "normas_sin_verificar": 0, "leyenda": ""}


def _norma_sucesora_ya_nombrada(derogada_por: str, texto: str) -> bool:
    """¿El dictamen ya nombra la norma que reemplazó a la derogada?

    `derogada_por` viene del corpus con una frase del estilo «derogada por la
    Resolución 948 de 2026 (14 de mayo)». Se saca de ahí el número y el año y
    se busca esa pareja en el dictamen. Si está, el lector ya tiene la
    información y el aviso solo hace ruido.
    """
    if not derogada_por or not texto:
        return False
    # La frase del corpus es prosa: «la derogó la Resolución 948 del 14 de
    # mayo de 2026, que rige desde su expedición (junto con las Resoluciones
    # 558 y 1884 de 2024)». Hay que engancharse al número que sigue al tipo
    # de norma —948— y no al primer par número+año que aparezca, que sería
    # el 1884 de 2024 y no es la sucesora.
    # 05-10-2026 (revisión): «la Circular EXTERNA 047» no se reconocía, porque
    # el número tenía que venir pegado al tipo de norma. Un escrito que ya
    # nombraba la 047 seguía con el aviso de la Circular 025 derogada.
    m = re.search(
        r"(?:resoluci[oó]n|ley|decreto|circular|acuerdo)(?:\s+(?:externa|conjunta))?"
        r"\s+(\d{2,5})\b"
        r"[^.;]{0,60}?\b((?:19|20)\d{2})\b",
        derogada_por,
        re.IGNORECASE,
    )
    if not m:
        return False
    numero, anio = m.group(1), m.group(2)
    return bool(
        re.search(
            rf"\b{re.escape(numero)}\s*(?:de|/)\s*{re.escape(anio)}\b",
            texto,
            re.IGNORECASE,
        )
    )


def _verificar_folios(texto: str, issues: list[dict], evidencia: Optional[str]) -> None:
    """Marca los folios que el dictamen cita y que no están en el expediente.

    Caso real 20-08-2026. Los CUPS y los soportes ya se verificaban, pero los
    FOLIOS no: el dictamen podía escribir «SEGÚN CONSTA EN EL FOLIO 25 DE LA
    HISTORIA CLÍNICA» sin que nadie hubiera abierto una historia clínica, y
    salía sellado con «citas verificadas · 0 hallazgos».

    Es la afirmación más fácil de tumbar que hay: la EPS pide el folio 25, no
    está, ratifica la glosa completa — y en el expediente queda una
    afirmación documental falsa firmada por el hospital.

    Por qué la revisión es confiable: la IA y este verificador leen EL MISMO
    texto. Si el folio no aparece en lo que la IA tuvo a la vista, la IA no lo
    leyó — se lo inventó.

    `evidencia` es ese texto (contexto de los PDF + texto de la glosa):
      · None  → el llamador no lo aportó; no se revisa (no se inventa un fallo).
      · ""    → no se leyó ningún soporte: CUALQUIER folio citado es inventado.
      · texto → se comparan uno a uno.
    """
    # `None` NO es lo mismo que `""`:
    #   ""   → «se analizó sin adjuntar nada»  → se revisa y se marca.
    #   None → «este camino no sabe qué se leyó» → no se opina.
    #
    # 21-08-2026. Dos llamadores pasan None a propósito y hay que dejarlos así:
    #
    #   · quality_gate/post_validator.check_citas_verificadas — solo recibe el
    #     texto y la EPS; no tiene el contexto de los PDF.
    #   · dictamen_postprocesor — BORRA las frases con citas inválidas. Si acá
    #     se marcaran afirmaciones documentales, borraría argumentación clínica
    #     legítima de dictámenes donde SÍ se adjuntaron soportes.
    #
    # Pasarles `""` para «cerrar el hueco» convertiría esto en una máquina de
    # avisos falsos, y un aviso equivocado en cada dictamen enseña al auditor a
    # ignorar los avisos. La protección de verdad corre en el camino de
    # GlosaService.analizar, que sí sabe qué se leyó.
    if evidencia is None:
        return
    try:
        from app.services.extractor_folios import folios_inventados
    except Exception:  # pragma: no cover - sin el extractor no se inventa un fallo
        return

    inventados = folios_inventados(texto or "", evidencia)
    if not inventados:
        return

    listado = ", ".join(str(f) for f in inventados[:8])
    if len(inventados) > 8:
        listado += f" (y {len(inventados) - 8} más)"
    plural = len(inventados) > 1
    sin_soportes = not (evidencia or "").strip()
    issues.append(
        {
            "tipo": "FOLIO_INVENTADO",
            "severidad": "ALTA",
            "cita": f"Folio{'s' if plural else ''} {listado}",
            "detalle": (
                (
                    f"El dictamen cita el{'os' if plural else ''} folio{'s' if plural else ''} "
                    f"{listado}, pero en este análisis NO se leyó ningún soporte: no había de "
                    "dónde sacar ese número."
                )
                if sin_soportes
                else (
                    f"El dictamen cita el{'os' if plural else ''} folio{'s' if plural else ''} "
                    f"{listado} y no aparece{'n' if plural else ''} en los soportes leídos del "
                    "expediente."
                )
            )
            + " La EPS pide ese folio, no lo encuentra y ratifica la glosa completa.",
            "sugerencia": (
                (
                    # Sin un solo soporte leído no sirve mandarlo a escribir
                    # «LA HISTORIA CLÍNICA ACREDITA…»: sería cambiar una
                    # afirmación sin respaldo por otra.
                    "Adjunte el soporte y vuelva a analizar, o quite la referencia "
                    "documental: sin soportes a la vista el dictamen no puede afirmar "
                    "qué dice la historia clínica, ni con folio ni sin él."
                )
                if sin_soportes
                else (
                    "Quite el número de folio y deje la referencia al documento "
                    "(«LA HISTORIA CLÍNICA ACREDITA...»), o adjunte el soporte donde "
                    "sí conste ese folio y vuelva a analizar."
                )
            ),
        }
    )


def _verificar_afirmaciones_documentales(
    texto: str, issues: list[dict], evidencia: Optional[str]
) -> None:
    """Marca lo que el dictamen afirma que dice un documento que nadie leyó.

    Caso real 20-08-2026 (CL0801, AXA COLPATRIA). Yesid analizó una glosa de
    pertinencia SIN adjuntar un solo soporte y el dictamen salió diciendo:

        «…CUMPLE CON LOS CRITERIOS CLÍNICOS DEL MÉDICO TRATANTE, QUIEN
         DOCUMENTÓ LA INDICACIÓN EN LA HISTORIA CLÍNICA INTEGRAL.»

    Sin citar folio, así que la verificación de folios lo dejaba pasar y salía
    con «7 citas contra corpus · 0 hallazgos» y el sello del Quality Gate.

    Es la misma mentira sin el número. En una glosa de pertinencia, lo que
    dice la historia clínica ES el punto en disputa: la EPS la pide, ve que la
    afirmación no sale de ahí, y ratifica.

    Solo se revisa cuando NO se leyó expediente. Con soportes a la vista haría
    falta leerlos de verdad para saber si la frase es fiel, y marcar por las
    dudas enseñaría al auditor a ignorar los avisos.
    """
    if evidencia is None:
        return
    try:
        from app.services.extractor_folios import (
            afirmaciones_documentales_sin_respaldo,
            listas_de_soportes_sin_respaldo,
        )
    except Exception:  # pragma: no cover - sin el extractor no se inventa un fallo
        return

    # 13-10-2026 (batería 9c39ebc3, BB-4): si la glosa ya nombra el documento que
    # falta, la sugerencia no pide que la entidad lo precise. Va al segundo
    # intento de la IA, y la orden no puede volver a entrar por aquí. Sin soporte
    # leído, lo que se tuvo a la vista (`evidencia`) es el texto de la glosa.
    # Solo se pregunta cuando hay hallazgo: con soportes leídos no lo hay.
    def _ya_lo_preciso() -> bool:
        return bool(_lo_que_precisa())

    # 14-10-2026 (batería b5dd0fd1, SM-05): la sugerencia de la lista de
    # soportes va tal cual al segundo intento, y «ofrezca por su nombre» salía
    # copiado en el escrito. Ahora lleva la oración que lo ofrece, la misma que
    # recibe la IA en el prompt (`glosa_ia_prompts.oracion_que_lo_ofrece`).
    def _lo_que_precisa() -> str:
        try:
            from app.services.lo_que_pide_la_entidad import documento_que_ya_preciso

            return documento_que_ya_preciso(evidencia or "")
        except Exception:  # noqa: BLE001 — sin saberlo, la sugerencia de siempre
            return ""

    def _ofrezcalo() -> str:
        from app.services.glosa_ia_prompts import _OFRECELO_SIN_LA_ORACION, oracion_que_lo_ofrece

        # 14-10-2026 (revisión en contra de la batería b5dd0fd1, R-01): sin un
        # nombre limpio, la orden que no se copia.
        oracion = oracion_que_lo_ofrece(_lo_que_precisa())
        if not oracion:
            return (
                _OFRECELO_SIN_LA_ORACION.replace("ofrece ", "ofrezca ", 1) + ". Ella ya lo precisó."
            )
        return (
            "ofrezca el documento que la entidad echa de menos con esta oración, sin "
            f"comillas: {oracion}. Ella ya lo precisó."
        )

    # 14-10-2026 (revisión en contra de la batería b5dd0fd1, R-08): la sugerencia
    # de AFIRMACION_SIN_SOPORTE la lee el auditor (`validador_dictamen` la cambia
    # antes del segundo intento). Iba recortada de la de arriba («…Ella ya lo
    # precisó, sin decir qué dice») y con «con esta oración, sin comillas», que es
    # una orden para la IA. Se arma entera para este sitio.
    def _ofrezcalo_sin_decir_que_dice() -> str:
        from app.services.glosa_ia_prompts import oracion_que_lo_ofrece

        oracion = oracion_que_lo_ofrece(_lo_que_precisa())
        return (
            "ofrezca el documento que la entidad echa de menos, sin decir qué dice (ella ya lo precisó)"
            + (f"; por ejemplo: {oracion}." if oracion else ".")
        )

    # 01-10-2026 (aprobado por Yesid): la lista de documentos que la factura
    # «incorpora» (la plantilla SO-G02), sin un solo soporte leído. Antes solo
    # salía de casualidad, por la palabra «REGISTRO» del renglón (VII).
    listas = listas_de_soportes_sin_respaldo(texto or "", evidencia)
    if listas:
        issues.append(
            {
                "tipo": "LISTA_DE_SOPORTES_SIN_RESPALDO",
                "severidad": "ALTA",
                "cita": listas[0][:160],
                "detalle": (
                    "El escrito dice que la factura trae una lista de documentos (o «la "
                    "totalidad de los soportes»), pero en este análisis NO se leyó ningún "
                    "soporte. La entidad pide el folio de cualquiera de ellos y la defensa "
                    "se cae."
                ),
                "sugerencia": (
                    "Diga lo que el hospital sí puede probar —la validación del Ministerio "
                    "(CUV) acredita la recepción del expediente— y "
                    + (
                        _ofrezcalo()
                        if _ya_lo_preciso()
                        else "exija a la entidad que precise qué documento y qué folio echa "
                        "de menos."
                    )
                ),
            }
        )

    afirmaciones = afirmaciones_documentales_sin_respaldo(texto or "", evidencia)
    if not afirmaciones:
        return

    plural = len(afirmaciones) > 1
    # 13-10-2026 (batería 9c39ebc3, N14; decisión de Yesid: «Sí, también el
    # RIPS»). Si lo que se afirma es lo que dice el RIPS, el aviso lo nombra a él
    # y no a la historia clínica, y la salida es la aprobada el 30-09: ofrecerlo
    # sin decir qué contiene. `documento` le dice lo mismo al segundo intento.
    try:
        from app.services.extractor_folios import solo_afirma_lo_que_dice_el_rips

        del_rips = solo_afirma_lo_que_dice_el_rips(texto or "", evidencia)
    except Exception:  # noqa: BLE001 — sin saberlo, el aviso de siempre
        del_rips = False
    if del_rips:
        issues.append(
            {
                "tipo": "AFIRMACION_SIN_SOPORTE",
                "severidad": "ALTA",
                "cita": afirmaciones[0][:160],
                "documento": "rips",
                "detalle": (
                    "El dictamen afirma lo que dice el RIPS —su estructura, sus campos o lo "
                    "que registra—, pero en este análisis NO se leyó ningún soporte: el RIPS no "
                    "le llegó a la IA. El hospital estaría certificando ante la entidad el "
                    "contenido de un archivo que nadie abrió"
                    + (f" ({len(afirmaciones)} frases)." if plural else ".")
                ),
                "sugerencia": (
                    "Adjunte el RIPS y vuelva a analizar —así la afirmación queda "
                    "respaldada—, o redacte sin afirmar su contenido: ofrezca el RIPS de la "
                    "factura para que la entidad lo verifique, sin decir qué dice."
                ),
            }
        )
        return
    issues.append(
        {
            "tipo": "AFIRMACION_SIN_SOPORTE",
            "severidad": "ALTA",
            "cita": afirmaciones[0][:160],
            "detalle": (
                f"El dictamen afirma lo que dice{'n' if plural else ''} un documento "
                "clínico, pero en este análisis NO se leyó ningún soporte. El hospital "
                "estaría certificando ante la EPS el contenido de una historia clínica "
                "que nadie abrió" + (f" ({len(afirmaciones)} frases)." if plural else ".")
            ),
            "sugerencia": (
                "Adjunte el soporte y vuelva a analizar —así la afirmación queda "
                "respaldada—, o redacte sin afirmar contenido: "
                + (
                    _ofrezcalo_sin_decir_que_dice()
                    if _ya_lo_preciso()
                    else "pida a la EPS que precise qué echa de menos y ofrezca el documento, "
                    "sin decir qué dice."
                )
            ),
        }
    )


def _verificar_documentos_no_recibidos(
    texto: str, issues: list[dict], recibidos: Optional[set[str]]
) -> None:
    """Avisa lo que el escrito afirma de un documento que no le llegó a la IA.

    Decisión de Yesid, 28-09-2026, sexta corrida de la HUS0000538275: el
    AU0601 (GL-4651) decía que «LA AUTORIZACIÓN EMITIDA POR EL SISTEMA DEL
    CONTRATANTE INCLUYE EXPRESAMENTE EL DRENAJE», y en el expediente no hay
    ninguna autorización. Solo avisa: severidad MEDIA, que no bloquea ni borra.
    Puede que el documento diga eso; lo que se sabe es que la IA no lo leyó.
    """
    if not recibidos:
        return
    try:
        from app.services.extractor_folios import afirmaciones_de_documentos_no_recibidos
    except Exception:  # pragma: no cover - sin el extractor no se inventa un aviso
        return
    for documento, frase in afirmaciones_de_documentos_no_recibidos(texto or "", recibidos):
        issues.append(
            {
                "tipo": "AFIRMACION_DE_DOCUMENTO_NO_RECIBIDO",
                "severidad": "MEDIA",
                "cita": frase[:160],
                "detalle": (
                    f"El escrito afirma lo que dice {documento}, y ese documento no le "
                    "llegó a la IA en este análisis: o no está en el expediente, o no "
                    "cupo entre los soportes que se le leyeron. Si la entidad lo pide y "
                    "no dice eso, ratifica."
                ),
                "sugerencia": (
                    f"Abra {documento} y confirme la frase antes de radicar, o quítela."
                ),
            }
        )


# ── Atribuirle a un artículo real un contenido que no es suyo ────────────
#
# POR QUÉ (24-08-2026). Una auditoría independiente de nueve dictámenes
# encontró que el Art. 57 de la Ley 1438 de 2011 se citó en tres expedientes
# (GL-190, GL-192 y GL-195) con TRES contenidos distintos, y ninguno es el
# suyo: «las decisiones de facturación son definitivas y no admiten recurso»,
# «la carga de la prueba corresponde a la entidad que impone la glosa» y «la
# carga de la prueba recae en la entidad». El Art. 57 real regula el trámite
# y los plazos de las glosas — 20 días hábiles para glosar, 15 para responder,
# 10 para decidir — y no dice una palabra ni de firmeza ni de prueba.
#
# El corpus del sistema NO tiene el error: se revisó y el Art. 57 guardado es
# el correcto. La invención ocurre al redactar.
#
# Las redes que ya existían solo miran lo que va ENTRE COMILLAS. Estas tres
# atribuciones iban sin comillas, parafraseadas, así que pasaron por las
# cuatro revisiones y el dictamen salió sellado como verificado.
#
# CÓMO SE ATRAPA SIN INVENTAR. No se puede exigir que una paráfrasis use las
# mismas palabras del artículo — parafrasear es legítimo. Pero una doctrina
# jurídica CON NOMBRE PROPIO es distinta: si un artículo de verdad reparte la
# carga de la prueba, su texto la nombra. Entonces la regla es estrecha y
# comprobable: cuando el dictamen dice que un artículo concreto «establece»
# una de estas doctrinas, se va al texto real de ESE artículo en el corpus y
# se mira si la nombra. Si no la nombra, se avisa. Nada más se revisa: una
# paráfrasis que no invoca ninguna doctrina con nombre no se toca.
#
# (nombre para el auditor, cómo se nombra en el dictamen, huella en el texto real)
DOCTRINAS_CON_NOMBRE: tuple[tuple[str, str, str], ...] = (
    # 13-10-2026 (batería 9c39ebc3, N18-2): «ARTÍCULO 57 DE LA LEY 1438 DE 2011,
    # QUE REGULA EL TRÁMITE DE GLOSAS Y LA CARGA PROBATORIA» es lo mismo dicho
    # con otra palabra.
    (
        "la carga de la prueba",
        r"CARGA\s+DE\s+LA\s+PRUEBA|INVERSI[ÓO]N\s+DE\s+LA\s+CARGA|CARGA\s+PROBATORIA",
        r"carga de la prueba|probatori|onus probandi",
    ),
    # 12-11-2026 (batería «al límite», tres corridas; L001 y L003). La glosa dice
    # «SEGÚN EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 CORRESPONDE A LA IPS DEMOSTRAR QUE
    # SON DOS ATENCIONES DISTINTAS», y el escrito lo repitió como propio: «DE
    # CONFORMIDAD CON EL ARTÍCULO 57…, CORRESPONDE A LA IPS DEMOSTRAR…» (L003, las
    # tres corridas; en la primera, «…A LA EPS DEMOSTRAR…») y «…ARTÍCULO 57, QUE
    # IMPONE A LA EPS LA CARGA DE PROBAR…» (L001). Es la misma doctrina de arriba
    # sin la palabra «prueba»: decir a quién le corresponde probar es repartir la
    # carga. El artículo se da por bueno si su texto habla de probar, demostrar o
    # acreditar. Fila aparte, para no cambiar lo que ya miraba la de arriba.
    (
        "la carga de la prueba",
        r"CARGA\s+DE\s+(?:PROBAR|DEMOSTRAR|ACREDITAR)\b"
        r"|\b(?:CORRESPONDE|INCUMBE|COMPETE)\s+A(?:L|\s+(?:LA|EL|LOS|LAS))?\s+"
        r"[A-ZÁÉÍÓÚÑ.]+(?:\s+[A-ZÁÉÍÓÚÑ.]+){0,4}?\s+(?:PROBAR|DEMOSTRAR|ACREDITAR)\b"
        r"|\bDEBER\s+DE(?:L|\s+(?:LA|EL|LOS|LAS))?\s+[A-ZÁÉÍÓÚÑ.]+(?:\s+[A-ZÁÉÍÓÚÑ.]+){0,4}?\s+"
        r"DE\s+(?:PROBAR|DEMOSTRAR|ACREDITAR)\b",
        r"carga de la prueba|probatori|onus probandi|\bprobar\b|\bdemostrar\b|\bacreditar\b",
    ),
    (
        "la firmeza de la decisión (que no admite recurso)",
        r"NO\s+ADMITEN?\s+RECURSO|IRRECURRIBLE|INIMPUGNABLE|"
        r"QUEDAN?\s+EN\s+FIRME|SON\s+DEFINITIVAS?\s+Y\s+NO",
        r"recurso|en firme|irrecurrible|inimpugnable|ejecutori",
    ),
    (
        "el silencio administrativo positivo",
        r"SILENCIO\s+ADMINISTRATIVO",
        r"silencio",
    ),
    (
        "la responsabilidad solidaria",
        r"RESPONSABILIDAD\s+SOLIDARIA|SOLIDARIAMENTE\s+RESPONSABLES?",
        r"solidar",
    ),
    ("la caducidad", r"\bCADUCIDAD\b", r"caducidad"),
    ("la prescripción", r"\bPRESCRIPCI[ÓO]N\b", r"prescripci"),
    (
        "la nulidad de pleno derecho",
        r"NULIDAD\s+DE\s+PLENO\s+DERECHO|NULIDAD\s+ABSOLUTA",
        r"nulidad",
    ),
    (
        "la presunción de veracidad, legalidad o buena fe",
        r"PRESUNCI[ÓO]N\s+DE\s+(?:VERACIDAD|LEGALIDAD|BUENA\s+FE)",
        r"presunci",
    ),
    # 14-09-2026 (mesa de pruebas, tanda 1). La glosa #2694 de DMBUG por
    # $6.390.700 apoyó TODO su argumento en «LA LEY 1438/2011, ARTÍCULO 56, QUE
    # ESTABLECE QUE LA ENTIDAD PAGADORA NO PUEDE EXIGIR DOCUMENTOS ADICIONALES
    # NO PREVISTOS EN EL MANUAL ÚNICO DE GLOSAS». El Art. 56 real se llama
    # «Pagos a los prestadores»: plazos, intereses de mora y prohibición de
    # auditoría previa. No dice una palabra de documentos adicionales.
    #
    # Lo que duele es que la regla SÍ existe y el dictamen la tenía al lado: es
    # el Art. 21 del Decreto 4747 de 2007 —«no podrá exigir soportes
    # adicionales a los definidos para el efecto por el Ministerio»—, que
    # ganaba el caso. El escrito salió sellado con «la revisión automática de
    # citas no encontró nada» porque esta lista miraba ocho temas y este no
    # era uno.
    #
    # El prompt ya lo prohibía en PROHIBICIONES DURAS («Citar Art. 56 ni Art.
    # 57 Ley 1438/2011 salvo que el plazo SEA el argumento») y la IA lo citó
    # igual: una prohibición que nadie comprueba no frena nada.
    (
        "la prohibición de exigir soportes o documentos adicionales",
        r"(?:DOCUMENTOS?|SOPORTES?|ANEXOS?)\s+(?:ADICIONALES?|NO\s+PREVISTOS?|DISTINTOS?)",
        r"soportes adicionales|documentos adicionales|anexos adicionales|"
        r"soportes distintos|documentos distintos|"
        r"soportes no previstos|documentos no previstos",
    ),
    # 05-10-2026 (GL-4893, aprobado por Yesid). «LEY 1438 DE 2011, ARTÍCULO 56,
    # QUE ESTABLECE LOS PLAZOS Y PROCEDIMIENTOS PARA LA PRESENTACIÓN DE GLOSAS»:
    # el 56 es de pagos; el de glosas es el 57. Es la misma confusión de la
    # glosa #2694 de arriba, con otro tema. Solo cuando lo que se le atribuye
    # al artículo EMPIEZA por el trámite («los plazos y procedimientos para la
    # presentación de glosas», «el trámite de glosas»). Nombrar las glosas de
    # paso no es decir que el artículo las regula: «no exigir documentos no
    # previstos en el manual único de glosas» (#2694) ya tiene su tema, y «los
    # soportes de las facturas para evitar glosas» no le atribuye eso.
    #
    # 13-10-2026 (batería 9c39ebc3): también «LOS TRÁMITES DE GLOSA» (N08-2) y
    # «LOS PLAZOS … EN GLOSAS» (N12-1). Las dos le atribuían el trámite al 56.
    (
        "el trámite de las glosas",
        r"^\s*(?:(?:EL|LA|LOS|LAS)\s+)?(?:TR[ÁA]MITES?|PROCEDIMIENTOS?|PRESENTACI[ÓO]N|"
        r"FORMULACI[ÓO]N|RESPUESTAS?|PLAZOS?|T[ÉE]RMINOS?|MANUAL|CAUSALES?|LEVANTAMIENTO|"
        r"RATIFICACI[ÓO]N)\b[^,;]{0,80}?\b(?:DE|PARA|A|EN)\s+(?:LAS?\s+)?GLOSAS?\b",
        r"glosa",
    ),
    # 23-11-2026 (HUS0000574652, SURA ARL). «EL ARTÍCULO 105 DE LA LEY 1438/2011
    # PROHÍBE LA INTROMISIÓN EN EL ACTO MÉDICO» salió «VALIDADO». El 105 se llama
    # «Autonomía profesional» y define esa autonomía; no prohíbe ninguna
    # intromisión. El propio corpus lo dice desde el 25-08 (`normativa_completa`,
    # Ley 1438 art. 105: «NO le atribuya la frase "las entidades no podrán
    # interferir"»), y nadie lo comprobaba. El artículo que sí habla de presión o
    # restricción sobre el profesional (el 17 de la Ley 1751: «se prohíbe todo
    # constreñimiento, presión o restricción…») no se marca.
    (
        "la prohibición de intromisión o interferencia en el acto médico",
        r"INTROMISI[ÓO]N|INJERENCIA|INTERFERENCIA|\bINTERFERIR\b",
        r"intromision|injerencia|interfer|constrenimiento|presion|restriccion",
    ),
)

# 25-08-2026 (3.ª auditoría). El dictamen GL-127 dijo «LA LEY 1438/2011 ART. 57
# IMPONE QUE LA CARGA DE LA PRUEBA RECAE EN LA EPS» y esta red no lo vio: la
# tabla de doctrinas SÍ tenía «carga de la prueba», pero el verbo «IMPONE» no
# estaba en esta lista, así que el patrón ni siquiera enganchaba la frase.
# Mismo tipo de agujero que el del conector comido: la defensa existía y una
# palabra de menos la dejaba pasar. Se agregan los verbos que aparecieron en
# los dictámenes reales (IMPONE, FIJA, OTORGA, EXIGE, OBLIGA...).
#
# 13-10-2026 (batería 9c39ebc3): el mismo agujero, con otros verbos. N19-3
# escribió «DECRETO 4747 DE 2007 ARTÍCULO 22, QUE PROHÍBE… EXIGIR SOPORTES
# ADICIONALES» (eso lo dice el 21), N18-2 «ARTÍCULO 57…, QUE REGULA… LA CARGA
# PROBATORIA», N08-2 y N13-2 «ARTÍCULO 56, QUE REGLAMENTA EL TRÁMITE DE GLOSAS».
# Ninguno tuvo aviso. Solo marca: no reescribe nada.
_VERBOS_DE_ATRIBUCION = (
    r"ESTABLECE|ESTABLECEN|DISPONE|DISPONEN|SEÑALA|SENALA|CONSAGRA|INDICA|"
    r"IMPONE|IMPONEN|FIJA|FIJAN|OTORGA|OTORGAN|EXIGE|EXIGEN|OBLIGA|OBLIGAN|"
    r"GARANTIZA|GARANTIZAN|FACULTA|AUTORIZA|RECONOCE|ATRIBUYE|CONFIERE|"
    r"PRECEPT[ÚU]A|PREV[ÉE]|CONTEMPLA|ORDENA|DETERMINA|ESTIPULA|REZA|"
    r"PRESCRIBE|CONFORME\s+AL\s+CUAL|SEG[ÚU]N\s+EL\s+CUAL|"
    r"PROH[ÍI]BEN?|REGLAMENTAN?|REGULAN?|REAFIRMAN?"
)

_NORMAS_CITABLES = r"LEY|DECRETO|RESOLUCI[ÓO]N|CIRCULAR|ACUERDO"

# Forma 1: «Art. 57 de la Ley 1438 de 2011, que establece que ...»
# 14-10-2026 (batería b5dd0fd1, N09-C): también con la contracción «DEL»
# («EL ARTÍCULO 22 DEL DECRETO 4747 DE 2007, QUE PROHÍBE…»). Sin ella la
# atribución a un decreto o a un acuerdo no se revisaba nunca. Solo marca.
PAT_ATRIBUCION_ART_PRIMERO = re.compile(
    r"(?:ART[ÍI]?CULOS?|ARTS?)\.?\s*(" + _NUMERO_DEL_ARTICULO_CITADO + r")\s*"
    r"(?:DEL\s+|DE\s+)?(?:LA\s+|EL\s+)?"
    r"(" + _NORMAS_CITABLES + r")\s*" + _ANTES_DEL_NUMERO + r"(\d{1,5})"
    r"\s*(?:DE\s+|" + _DEL_ANIO + r"|\s*[/\-]\s*)(\d{2,4})"
    r"[^.;]{0,40}?[,\s]+(?:QUE\s+)?(?:" + _VERBOS_DE_ATRIBUCION + r")\b"
    r"\s*(?:QUE\s*)?:?\s*"
    r"([^.;]{10,400})",
    re.IGNORECASE,
)

# Forma 2: «La Ley 1438 de 2011, en su artículo 57, establece que ...»
PAT_ATRIBUCION_NORMA_PRIMERO = re.compile(
    r"(" + _NORMAS_CITABLES + r")\s*" + _ANTES_DEL_NUMERO + r"(\d{1,5})"
    r"\s*(?:DE\s+|" + _DEL_ANIO + r"|\s*[/\-]\s*)(\d{2,4})"
    r"[,\s]+EN\s+SU\s+(?:ART[ÍI]?CULO|ART)\.?\s*(" + _NUMERO_DEL_ARTICULO_CITADO + r")"
    r"[^.;]{0,40}?[,\s]+(?:QUE\s+)?(?:" + _VERBOS_DE_ATRIBUCION + r")\b"
    r"\s*(?:QUE\s*)?:?\s*"
    r"([^.;]{10,400})",
    re.IGNORECASE,
)


# Forma 3 (25-08-2026, GL-127): «La Ley 1438/2011 Art. 57 impone que ...» —
# la norma primero y el artículo pegado detrás, SIN el «en su». Las dos formas
# de arriba no la cubrían, así que la atribución falsa de ese dictamen pasó
# derecho hasta el papel. Es la tercera vez en el día que un patrón demasiado
# estrecho deja pasar un defecto que la defensa ya sabía detectar.
# 13-11-2026 (batería «al límite», sexta corrida, L001): también con el artículo
# «EL» delante: «EN VIRTUD DE LA LEY 1438 DE 2011, EL ARTÍCULO 57 ESTABLECE QUE
# CORRESPONDE A LA IPS DEMOSTRAR LA EXISTENCIA DE DOS ATENCIONES DISTINTAS» salió
# LISTO. Medido contra los 809 escritos guardados, solo cambia ese. Si el artículo
# es de otra norma («…, EL ARTÍCULO 22 DEL DECRETO 4747…»), no se le atribuye a esta.
PAT_ATRIBUCION_NORMA_ART_PEGADO = re.compile(
    r"(" + _NORMAS_CITABLES + r")\s*" + _ANTES_DEL_NUMERO + r"(\d{1,5})"
    r"\s*(?:DE\s+|" + _DEL_ANIO + r"|\s*[/\-]\s*)(\d{2,4})"
    r"[,\s]+(?:EL\s+)?(?:ART[ÍI]?CULOS?|ARTS?)\.?\s*(" + _NUMERO_DEL_ARTICULO_CITADO + r")"
    r"(?!\s*,?\s*(?:DE|DEL)\s+(?:LA\s+|EL\s+)?(?:" + _NORMAS_CITABLES + r")\b)"
    r"[^.;]{0,40}?[,\s]+(?:QUE\s+)?(?:" + _VERBOS_DE_ATRIBUCION + r")\b"
    r"\s*(?:QUE\s*)?:?\s*"
    r"([^.;]{10,400})",
    re.IGNORECASE,
)


def _texto_real_del_articulo(
    tipo: str, numero: str, anio: str, art: str, normas: dict
) -> Optional[str]:
    """Devuelve el texto de LA NORMA para ese artículo, o None si no se puede.

    Se exige que el artículo traiga cuerpo de verdad (200 caracteres): contra
    un resumen de dos renglones no se puede afirmar que algo «no está», y
    acusar en falso es peor que no revisar.

    25-08-2026 — SOLO EL EPÍGRAFE Y EL TEXTO DE LA NORMA. Antes esta función
    devolvía también los campos «aplicacion» y «keywords», que son comentario
    NUESTRO sobre cómo usar el artículo, no la ley.

    Eso volvía la revisión inútil por el peor camino: al artículo 57 de la Ley
    1438 se le puso una nota que dice «NO le atribuya la carga de la prueba: el
    artículo no la menciona» — y esa nota, al concatenarse, hacía que la malla
    encontrara «carga de la prueba» en lo que creía ser el texto legal y diera
    por buena justo la atribución que la nota prohibía.

    Es la misma autocertificación que este motor lleva todo el día corrigiendo,
    en su versión más incómoda: la advertencia se desactivaba a sí misma.
    """
    clave = _buscar_clave_norma(tipo[:3].lower(), numero, anio, normas)
    if not clave:
        return None
    articulos = (normas.get(clave) or {}).get("articulos") or {}
    datos = None
    for k, v in articulos.items():
        if str(k) == str(art):
            datos = v
            break
    if not isinstance(datos, dict):
        return None
    cuerpo = " ".join(str(datos.get(campo) or "") for campo in ("titulo", "texto"))
    return cuerpo if len(cuerpo) >= 200 else None


def _lo_que_se_le_atribuye(contenido: str) -> str:
    """Recorta la frase a lo que el artículo de verdad «establece».

    Hace falta para no acusar en falso. En una frase como

        «conforme al Art. 21, que establece el trámite de glosas, la carga
         de la prueba corresponde a la EPS»

    al artículo se le atribuye SOLO «el trámite de glosas»; lo que va después
    de la coma es otra afirmación del redactor. Sin este recorte se marcaría un
    dictamen correcto — y una alarma en falso sobre un documento que se radica
    ante la EPS es peor que no revisar, porque enseña al auditor a no creerle a
    las alarmas.

    Distinguir las dos formas es cuestión de una coma. El inciso ABRE con coma:

        «establece que, en el trámite de glosas, la carga de la prueba…»
                      ↑ acá empieza un paréntesis; lo atribuido viene después

    mientras que la segunda oración NO:

        «establece el trámite de glosas, la carga de la prueba…»
                     ↑ esto es lo atribuido; lo de después ya es otra cosa
    """
    texto = (contenido or "").strip()
    if not texto.startswith(","):
        return texto.split(",")[0].strip()
    # Abre con coma: es un inciso. Lo atribuido viene después de cerrarlo.
    partes = [p.strip() for p in texto.split(",")]
    despues_del_inciso = ", ".join(p for p in partes[2:] if p).strip()
    return despues_del_inciso or " ".join(p for p in partes[1:] if p).strip()


# 13-10-2026 (revisión en contra de la batería 9c39ebc3, R2-04). «LEY 1438 DE
# 2011, ARTÍCULOS 56 Y 57, QUE REGULAN EL TRÁMITE DE LAS GLOSAS» le atribuye el
# tema a los dos artículos juntos, y el 57 sí lo trata; la red acusaba al 56 solo
# (con «ESTABLECEN» ya pasaba antes de los verbos del 13-10). Si entre el artículo
# y el verbo se nombra otro artículo («Y 57», «Y EL ARTÍCULO 57»), el tema se
# busca en todos los citados juntos. Si ese otro es de otra norma, no hay con qué
# comparar y no se acusa. Solo marca: no reescribe nada.
# 01-12-2026 (MG-36): con el número con puntos del Decreto 780 entero
# (`_NUMERO_DEL_ARTICULO_CITADO`); antes «Y 2.5.3.4.4.3» se leía como «Y 2».
_RE_LISTA_DE_ARTICULOS = re.compile(
    r"^\s*((?:(?:,|\bY\b|\bE\b)\s*" + _NUMERO_DEL_ARTICULO_CITADO + r"\b\s*)+)", re.IGNORECASE
)
_RE_OTRO_ARTICULO = re.compile(
    r"\b(?:ART[ÍI]?CULOS?|ARTS?)\.?\s*(" + _NUMERO_DEL_ARTICULO_CITADO + r")\b", re.IGNORECASE
)
_RE_OTRA_NORMA = re.compile(r"\b(?:" + _NORMAS_CITABLES + r")\b", re.IGNORECASE)


def _otros_articulos_citados(entre: str) -> list[str]:
    """Los artículos que se citan junto con el primero, en lo que va de él (o de
    la norma, si el artículo va primero) al verbo."""
    lista = _RE_LISTA_DE_ARTICULOS.match(entre or "")
    otros = re.findall(_NUMERO_DEL_ARTICULO_CITADO, lista.group(1)) if lista else []
    return otros + _RE_OTRO_ARTICULO.findall(entre or "")


# ── La atribución sin verbo (12-11-2026) ──
#
# POR QUÉ. Batería «al límite», L003, en las tres corridas: la glosa trae «SEGÚN
# EL ARTÍCULO 57 DE LA LEY 1438 DE 2011 CORRESPONDE A LA IPS DEMOSTRAR QUE SON DOS
# ATENCIONES DISTINTAS» y el escrito lo repitió como fundamento propio: «DE
# CONFORMIDAD CON EL ARTÍCULO 57 DE LA LEY 1438 DE 2011, CORRESPONDE A LA IPS
# DEMOSTRAR QUE SE TRATA DE ATENCIONES DISTINTAS». El hospital queda escribiendo
# en su contra con una norma que no dice eso, y el revisor contestó «0
# hallazgos»: las tres formas de arriba piden un verbo («…, QUE ESTABLECE…») y
# aquí no hay ninguno.
#
# LA REGLA, la misma del 28-10 para la norma entera. Cuando el hospital se apoya
# en el artículo («DE CONFORMIDAD CON…», «EN VIRTUD DE…», «SEGÚN…») y detrás de
# la cita va una coma, lo atribuido es la cláusula que sigue. Se mira solo contra
# las doctrinas con nombre, igual que con verbo.
#
# NO SE REVISA, para no acusar en falso:
# - si entre la cita y la coma hay algo más («… DE 2011 Y EL ARTÍCULO 167 DEL
#   CÓDIGO GENERAL DEL PROCESO, CORRESPONDE…»): no se sabe a cuál se le atribuye;
# - si la cláusula nombra otra norma u otro artículo;
# - si la cláusula empieza por el verbo o por «QUE» («…, QUE ESTABLECE…», «…, QUE
#   DEFINE…»): es la atribución con verbo, que miran las tres formas de arriba con
#   su lista de verbos. Esta regla no la amplía;
# - si lo dice la entidad o es la glosa transcrita (`_lo_usa_como_fundamento`):
#   «LA ENTIDAD SOSTIENE QUE, SEGÚN EL ARTÍCULO 57…, CORRESPONDE A LA IPS
#   DEMOSTRAR…» es justo lo que el escrito debe poder repetir para rebatirlo.
# Solo marca: no reescribe nada.
_LA_CLAUSULA_DETRAS_DE_LA_COMA = re.compile(r"\s*,\s*(?P<contenido>[^.;]{10,400})")
_EMPIEZA_POR_EL_VERBO = re.compile(
    r"\s*(?:QUE\b|(?:" + _VERBOS_DE_ATRIBUCION + r")\b)", re.IGNORECASE
)


def _atribuciones_sin_verbo(texto: str) -> list[tuple[str, str, str, str, str, str]]:
    """Las citas de artículo en que el hospital se apoya sin verbo, con la
    cláusula que les sigue: (artículo, tipo, número, año, cláusula, "")."""
    citas = [
        (m.start(), m.end(), m.group(1), m.group(2), m.group(3), m.group(4))
        for m in PAT_ARTICULO.finditer(texto)
        if m.group(2)
    ] + [
        (m.start(), m.end(), m.group(4), m.group(1), m.group(2), m.group(3))
        for m in PAT_ARTICULO_DESPUES.finditer(texto)
    ]
    salida = []
    for ini, fin, art, tipo, numero, anio in citas:
        if not _FUNDAMENTO_DELANTE.search(texto[max(0, ini - 80) : ini]):
            continue
        detras = _LA_CLAUSULA_DETRAS_DE_LA_COMA.match(texto, fin)
        if not detras:
            continue
        contenido = detras.group("contenido")
        if _EMPIEZA_POR_EL_VERBO.match(contenido):
            continue
        if _CITA_OTRA_NORMA.search(_lo_que_se_le_atribuye(contenido)):
            continue
        if not _lo_usa_como_fundamento(texto, ini, fin):
            continue
        salida.append((art, tipo, numero, anio, contenido, ""))
    return salida


def _verificar_atribuciones(texto: str, issues: list[dict], normas: dict) -> int:
    """Revisa que lo que el dictamen le atribuye a un artículo sea suyo.

    Devuelve cuántas atribuciones alcanzó a revisar, para que el contador de
    «citas verificadas» diga la verdad sobre el trabajo hecho.
    """
    revisadas = 0
    vistas: set[str] = set()
    candidatas: list[tuple[str, str, str, str, str, str]] = []
    # Lo que va del artículo (o del año de la norma, si el artículo va primero)
    # al verbo: ahí se nombran los demás artículos citados juntos (R2-04).
    for m in PAT_ATRIBUCION_ART_PRIMERO.finditer(texto):
        art, tipo, numero, anio, contenido = m.groups()
        candidatas.append((art, tipo, numero, anio, contenido, texto[m.end(4) : m.start(5)]))
    for m in PAT_ATRIBUCION_NORMA_PRIMERO.finditer(texto):
        tipo, numero, anio, art, contenido = m.groups()
        candidatas.append((art, tipo, numero, anio, contenido, texto[m.end(4) : m.start(5)]))
    for m in PAT_ATRIBUCION_NORMA_ART_PEGADO.finditer(texto):
        tipo, numero, anio, art, contenido = m.groups()
        candidatas.append((art, tipo, numero, anio, contenido, texto[m.end(4) : m.start(5)]))
    # Sin verbo (12-11-2026): «DE CONFORMIDAD CON EL ARTÍCULO 57…, CORRESPONDE A…».
    candidatas.extend(_atribuciones_sin_verbo(texto))

    for art, tipo, numero, anio, contenido, entre in candidatas:
        if len(anio) == 2:
            anio = "20" + anio if int(anio) < 50 else "19" + anio
        real = _texto_real_del_articulo(tipo, numero, anio, art, normas)
        if real is None:
            continue  # sin texto real no hay con qué comparar: otras redes lo miran
        otros = [a for a in _otros_articulos_citados(entre) if a != art]
        if otros:
            if _RE_OTRA_NORMA.search(entre):
                continue  # citado junto con otra norma: no hay con qué comparar
            reales = [_texto_real_del_articulo(tipo, numero, anio, a, normas) for a in otros]
            if any(r is None for r in reales):
                continue
            real = " ".join([real, *reales])
        revisadas += 1
        real_norm = _normalizar(real)
        atribuido = _lo_que_se_le_atribuye(contenido)
        for nombre, como_se_nombra, huella in DOCTRINAS_CON_NOMBRE:
            if not re.search(como_se_nombra, atribuido, re.IGNORECASE):
                continue
            if re.search(huella, real_norm, re.IGNORECASE):
                continue  # el artículo sí trata de eso: la atribución se sostiene
            firma = f"{tipo.upper()}|{numero}|{anio}|{art}|{nombre}"
            if firma in vistas:
                continue
            vistas.add(firma)
            frase = atribuido.strip()
            issues.append(
                {
                    "tipo": "ATRIBUCION_FALSA",
                    "severidad": "ALTA",
                    "cita": f"Art. {art} {tipo.title()} {numero}/{anio}",
                    "detalle": (
                        # «del decreto», no «de la decreto» (01-12-2026: con el 780
                        # cargado, este aviso sale más con decretos).
                        f"El dictamen dice que el Art. {art} "
                        f"{'del' if tipo.upper().startswith(('DEC', 'ACU')) else 'de la'} "
                        f"{tipo.lower()} {numero} de {anio} trata sobre {nombre}, y el texto real de "
                        f"ese artículo no lo menciona. Lo atribuido: "
                        f"«{frase[:180]}{'...' if len(frase) > 180 else ''}»."
                    ),
                    "sugerencia": (
                        f"Cita el artículo que de verdad regula {nombre}, o quita esa "
                        f"atribución y usa el Art. {art} para lo que sí dice. Radicado "
                        "así, la EPS puede desmontar el argumento mostrando el texto."
                    ),
                }
            )
    return revisadas


# ── Lo que se le atribuye a la norma ENTERA (28-10-2026) ─────────────────
#
# POR QUÉ. Prueba a mano de Yesid del 28-10, caso 3 (FAMISANAR, FA0201): «EN
# VIRTUD DE LA RESOLUCIÓN 2284/2023 DEL MINISTERIO DE SALUD, QUE ESTABLECE LOS
# CRITERIOS DE GLOSA Y RECHAZA LA SUPRESIÓN DE SERVICIOS SIN PRUEBA DE
# DUPLICIDAD». El escrito salió «✓ VALIDADO» con «0 hallazgos»: la revisión de
# arriba compara lo que se le atribuye a un ARTÍCULO con el texto de ese
# artículo, y aquí no había artículo. La 2284 no dice nada de supresión, de
# prueba ni de duplicidad.
#
# EL DATO es el texto oficial de la norma entera («materias_verificadas», de
# app/data/materias_de_las_normas.json, copiado del normograma de la
# Supersalud). Lo atribuido se parte en sus pedazos («LOS CRITERIOS DE GLOSA» /
# «RECHAZA LA SUPRESIÓN…»), y un pedazo se da por ajeno a la norma solo si
# NINGUNA de sus palabras con contenido aparece en ese texto. La regla es
# estrecha a propósito: parafrasear es legítimo, y basta una palabra de la norma
# («GLOSA») para no acusar. Lo que se escapa (una paráfrasis falsa que comparte
# una palabra con la norma) es menos grave que una alarma falsa sobre un escrito
# bueno, que enseña al auditor a no creerle al revisor.
#
# NO SE REVISA, porque no hay con qué comparar sin acusar en falso:
# - la norma sin «materias_verificadas»;
# - un artículo, parágrafo, numeral o anexo de la norma (eso lo mira la
#   revisión por artículo);
# - el verbo en plural, o la norma nombrada junto con otra («LA 2284 … Y EL
#   DECRETO 1795/2000, QUE REGULAN…», caso 2): no se sabe qué le toca a cada una;
# - lo que dice la entidad y no el hospital (`_lo_usa_como_fundamento`);
# - el pedazo con un código o una cifra («LA CAUSAL TA0201», caso 6): puede
#   estar en un anexo, y los anexos no están cargados.
# Solo marca: no reescribe nada. El hallazgo es ATRIBUCION_FALSA en ALTA, como
# el del artículo: deja el escrito NO LISTO (`_bloqueos_para_radicar`) y el
# limpiador de citas no le borra oraciones (`dictamen_postprocesor`).
PAT_NORMA_ENTERA = re.compile(
    r"\b(RESOLUCI[ÓO]N|RES\.?|DECRETO|DEC\.?|LEY|CIRCULAR(?:\s+CONJUNTA|\s+EXTERNA)?|ACUERDO)"
    r"\s*" + _ANTES_DEL_NUMERO + r"(\d{1,5})\s*(?:DE\s+|" + _DEL_ANIO + r"|[/\-]\s*)(\d{2,4})\b",
    re.IGNORECASE,
)
# Detrás de la norma: quién la expidió, si va, y el verbo con lo que se le atribuye.
_LO_QUE_LE_ATRIBUYEN = re.compile(
    r"(?:\s+(?:DEL?|DE\s+LA)\s+[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ ]{2,60}?|\s*\([^()\n]{2,80}\))?"
    r"\s*,?\s*(?:QUE\s+)?(?P<verbo>" + _VERBOS_DE_ATRIBUCION + r")\b"
    r"\s*(?:QUE\s*)?:?\s*(?P<contenido>[^.;]{6,400})",
    re.IGNORECASE,
)
_UNA_PARTE_DE_LA_NORMA_DELANTE = re.compile(
    r"\b(?:ART[ÍI]?CULOS?|ARTS?|PAR[ÁA]GRAFOS?|NUMERAL(?:ES)?|LITERAL(?:ES)?|INCISOS?"
    r"|ANEXOS?)\b[^.;]{0,30}$",
    re.IGNORECASE,
)
_OTRA_NORMA_DELANTE_CON_Y = re.compile(
    r"\b(?:" + _NORMAS_CITABLES + r"|C[ÓO]DIGO)\b[^.;]{0,100}?\b(?:Y|E)\s+(?:(?:LA|EL)\s+)?$",
    re.IGNORECASE,
)
_PEDAZOS_DE_LO_ATRIBUIDO = re.compile(r"\s*(?:\bY\b|\bE\b|\bAS[ÍI]\s+COMO\b)\s*", re.IGNORECASE)
_ES_VERBO_DE_ATRIBUCION = re.compile(r"^(?:" + _VERBOS_DE_ATRIBUCION + r")$", re.IGNORECASE)
# Palabras que no dicen de qué trata una norma: las de relleno, y las que traen
# casi todas las normas de salud («servicios», «salud», «entidades»…). Ya
# normalizadas (minúscula y sin tilde), de cuatro letras o más.
_PALABRAS_SIN_MATERIA = frozenset(
    (
        "para como entre sobre desde hasta contra segun cual cuales cuyo cuya dicha dicho "
        "dichos dichas este esta estos estas esto todo toda todos todas cada otro otra otros "
        "otras mismo misma mismos mismas aquel aquella donde cuando porque pues tanto solo "
        "tambien ademas mediante sino tales alguna alguno algunos algunas ningun ninguna "
        "debe deben debera deberan puede pueden podra podran sera seran sido haya hayan "
        "tiene tienen tener hace hacen "
        "servicio servicios salud entidad entidades sistema general seguridad social "
        "nacional ministerio proteccion norma normas resolucion decreto circular leyes "
        "articulo articulos"
    ).split()
)
# (cómo se nombra, con qué artículo: «a la Resolución», «al Decreto»)
_TIPO_DE_NORMA = {
    "res": ("Resolución", "la"),
    "dec": ("Decreto", "el"),
    "ley": ("Ley", "la"),
    "cir": ("Circular", "la"),
    "acu": ("Acuerdo", "el"),
}
_PREFIJOS_DE_LA_NORMA: dict[str, frozenset] = {}


def _prefijos_del_texto_oficial(clave: str, texto: str) -> frozenset:
    """Los comienzos (4, 5 y 6 letras) de cada palabra del texto oficial."""
    if clave not in _PREFIJOS_DE_LA_NORMA:
        palabras = _normalizar(re.sub(r"https?://\S+", " ", texto)).split()
        _PREFIJOS_DE_LA_NORMA[clave] = frozenset(
            w[:k] for w in palabras for k in (4, 5, 6) if len(w) >= k
        )
    return _PREFIJOS_DE_LA_NORMA[clave]


# ── Lo que va después de la «Y» (verificación del 28-10-2026) ──
#
# POR QUÉ. Partir lo atribuido en cada «Y» y juzgar sola la cola dejaba NO LISTO
# escritos buenos. «LA 2284 …, QUE ESTABLECE EL PROCEDIMIENTO DE GLOSAS Y
# RECLAMACIONES» (batería del 28-10, N18 vuelta 1, 9 de 10 a mano) quedaba acusado
# por «RECLAMACIONES», que no está en el texto oficial; igual «TAXATIVAS E
# INMODIFICABLES», «ESPECÍFICA Y MOTIVADA», «GLOBALES Y GENÉRICAS» o «SON TAXATIVAS
# Y NO ADMITEN INTERPRETACIÓN EXTENSIVA», que son el art. 4 dicho con otras
# palabras.
#
# LA REGLA. La cola se juzga sola cuando es OTRA cosa que se le atribuye a la
# norma, y eso se ve en cómo empieza:
# - por un artículo o por «QUE» («… Y LA COBERTURA DEL PLAN DE BENEFICIOS», «… Y
#   QUE LA EPS DEBE PROBAR…»): otra materia;
# - por uno de los verbos de lo que hace una norma, en singular, con «NO»,
#   «TAMBIÉN» o «ADEMÁS» delante o sin ellos («… Y RECHAZA LA SUPRESIÓN…», caso 3
#   de la prueba a mano; «… Y REQUIERE PRUEBA DE EXCLUSIÓN», N10-1 de b5dd0fd1):
#   otra cosa que la norma haría. El verbo no es la materia y no se compara.
# Cualquier otra cola (un sustantivo o un adjetivo de la misma lista, el segundo
# verbo de la oración que va detrás de «QUE», como «NO ADMITEN») es parte del
# mismo núcleo, el pedazo de antes, y va con él: si el núcleo trae una palabra de
# la norma, no se acusa. El núcleo se sigue juzgando solo: una cola nunca lo
# rescata («LOS ERRORES FORMALES SON SUBSANABLES Y NO IMPONEN RECHAZO», N19-3).
#
# Un verbo que no está en la lista hace que la cola vaya con su núcleo: se escapa
# una atribución falsa antes que acusar una buena (la regla de arriba).
#
# 28-10-2026 (segunda verificación): «Y PROSCRIBE…», «Y DESAUTORIZA…», «Y SE OPONE
# A…» y «Y A SU VEZ RECHAZA…» son lo que hace una norma y se escapaban. Se
# sumaron. «ADMITE» y «TOLERA» no: «… ES TAXATIVA Y NO ADMITE INTERPRETACIÓN
# EXTENSIVA» es el art. 4 de la 2284 dicho en singular (la lista, la
# codificación), y juzgado solo se acusaría en falso.
_EMPIEZA_OTRA_MATERIA = frozenset("la el los las lo un una unos unas su sus que".split())
_VERBOS_DE_LO_QUE_HACE_UNA_NORMA = frozenset(
    (
        "establece dispone senala consagra indica impone fija otorga exige obliga garantiza "
        "faculta autoriza reconoce atribuye confiere preceptua preve contempla ordena determina "
        "estipula prescribe prohibe reglamenta regula reafirma "
        "rechaza requiere permite impide sanciona presume define adopta condiciona limita "
        "restringe excluye incluye asigna radica traslada protege ampara confirma expresa "
        "invalida anula descarta niega veda considera supedita contiene crea instituye exonera "
        "exime proscribe desautoriza opone"
    ).split()
)
_ANTES_DEL_VERBO = frozenset("no tambien ademas se".split())


def _verbo_al_comienzo(palabras: list[str]) -> int:
    """Cuántas palabras del comienzo son el verbo de lo que hace la norma, con su
    «NO», «TAMBIÉN», «ADEMÁS», «SE» o «A SU VEZ» delante (0 si no empieza por uno
    de esos verbos)."""
    i = 0
    while i < len(palabras):
        if palabras[i] in _ANTES_DEL_VERBO:
            i += 1
        elif palabras[i : i + 3] == ["a", "su", "vez"]:
            i += 3
        else:
            break
    if i < len(palabras) and palabras[i] in _VERBOS_DE_LO_QUE_HACE_UNA_NORMA:
        return i + 1
    return 0


def _se_juzga_sola(cola: str) -> bool:
    """¿Lo que va después de la «Y» es otra cosa que se le atribuye a la norma?"""
    palabras = _normalizar(cola).split()
    return bool(palabras) and (
        palabras[0] in _EMPIEZA_OTRA_MATERIA or _verbo_al_comienzo(palabras) > 0
    )


def _pedazo_ajeno_a_la_norma(pedazo: str, prefijos: frozenset) -> bool:
    """¿Ninguna palabra con contenido del pedazo aparece en el texto oficial?

    Si el pedazo empieza por el verbo de lo que se le atribuye («… DE GLOSA Y
    REQUIERE PRUEBA DE EXCLUSIÓN», batería b5dd0fd1, N10-1), el verbo no es la
    materia: «se requiere» está en los considerandos de la 2284 y no dice que
    trate de prueba.
    """
    palabras = _normalizar(pedazo).split()
    if any(re.search(r"\d", w) for w in palabras):
        return False  # un código o una cifra: puede estar en un anexo no cargado
    n_verbo = _verbo_al_comienzo(palabras)
    if n_verbo and len(palabras) > n_verbo:
        palabras = palabras[n_verbo:]
    con_contenido = [
        # La «objeción» es la glosa: la norma dice «glosa» y el escrito puede decir
        # «objeción» («LA 2284…, QUE EXIGE PRECISIÓN EN LA OBJECIÓN», texto fijo
        # del dictamen directo, es su art. 4: «identificar las causas específicas
        # de glosas»).
        "glosa" if w.startswith(("objec", "objet")) else w
        for w in palabras
        if len(w) >= 4 and w not in _PALABRAS_SIN_MATERIA and not _ES_VERBO_DE_ATRIBUCION.match(w)
    ]
    return bool(con_contenido) and not any(w[:6] in prefijos for w in con_contenido)


# ── Lo que la cita le atribuye a un artículo que el motor SÍ tiene (01-12-2026) ──
#
# Fase 1 del plan de normativa (MG-36). La revisión de la norma entera (arriba) no
# mira los artículos, y la de los artículos solo conoce las doctrinas con nombre y
# los verbos de su lista. Lo que va detrás de la cita se mira cuando le atribuye
# algo: empieza por «QUE» o por el verbo de lo que hace una norma («…, ART. 1,
# DISPONE QUE…», «…, ARTÍCULO 1, QUE DELIMITA…»). Se compara con la regla de la
# norma entera, contra el texto del artículo. No se mira la cláusula que nombra
# otra norma u otro artículo: no se sabe a cuál le toca.
_LA_CLAUSULA_DETRAS_DEL_ARTICULO = re.compile(r"\s*,?\s*(?P<contenido>[^.;]{6,400})")


def _lo_que_no_trae_el_articulo(texto: str, art, tipo, numero, anio, articulos: dict) -> str:
    """Lo que la cita le atribuye al artículo sin una sola palabra de su texto, o ""."""
    articulo = articulos.get(str(art)) or articulos.get(art) or {}
    real = str(articulo.get("texto") or "") if isinstance(articulo, dict) else ""
    if not real:
        return ""
    llave = _llave_de_la_cita(art, tipo, numero, anio)
    palabras_reales = _normalizar(re.sub(r"https?://\S+", " ", real)).split()
    prefijos = frozenset(w[:k] for w in palabras_reales for k in (4, 5, 6) if len(w) >= k)
    for patron, grupos in ((PAT_ARTICULO, (1, 2, 3, 4)), (PAT_ARTICULO_DESPUES, (4, 1, 2, 3))):
        for m in patron.finditer(texto):
            cita = tuple(m.group(g) for g in grupos)
            if not cita[1] or _llave_de_la_cita(*cita) != llave:
                continue
            detras = _LA_CLAUSULA_DETRAS_DEL_ARTICULO.match(texto, m.end())
            if not detras:
                continue
            clausula = detras.group("contenido")
            palabras = _normalizar(clausula).split()
            # Lo que sigue a una cita entre paréntesis, o lo que empieza por «SE» y el
            # verbo, lo dice el escrito, no el artículo: «(ART. 2 LEY 1751/2015) SE
            # REAFIRMA QUE LA COBERTURA ES INTEGRAL» (c01 de la 549506).
            if not palabras or clausula.lstrip().startswith(")") or palabras[0] == "se":
                continue
            if not (palabras[0] == "que" or _verbo_al_comienzo(palabras)):
                continue
            atribuido = _lo_que_se_le_atribuye(re.sub(r"^\s*QUE\s+", "", clausula, flags=re.I))
            if _CITA_OTRA_NORMA.search(atribuido):
                continue
            if re.search(r"[«»\"“”]", atribuido):
                continue  # lo que va entre comillas lo revisa la cita literal (CITA_LITERAL_FALSA)
            if _pedazo_ajeno_a_la_norma(atribuido, prefijos):
                return atribuido.strip()
    return ""


# ── Lo que la norma NO dice (28-10-2026, segunda verificación) ──
#
# POR QUÉ. A la Circular 030 de 2013 la IA le atribuye que «los errores formales
# son subsanables» (prueba a mano de Yesid, caso 1, y la batería del 28-10: N13,
# N18-3, N19, N24-1). La 030 trata de la aclaración de cuentas y la depuración de
# cartera, y su texto no trae ni una vez «error», «formal» ni «subsan». La regla de
# arriba no lo veía cuando lo atribuido compartía otra palabra con el texto («LOS
# ERRORES FORMALES EN LA FACTURACIÓN SON SUBSANABLES»: «facturación» sí está), ni
# cuando la cita va sin verbo («EN APLICACIÓN DE LA CIRCULAR 030/2013, LOS ERRORES
# FORMLES… SON SUBSANABLES», el caso 1 tal cual).
#
# EL DATO es «lo_que_no_dice» de la norma en app/data/materias_de_las_normas.json:
# grupos de raíces que el texto oficial no tiene (una prueba lo comprueba contra
# ese texto). Si lo atribuido trae todas las raíces de un grupo, es atribución
# falsa, con o sin otras palabras de la norma. Sin verbo, lo atribuido es la
# cláusula que sigue a la cita cuando el hospital se apoya en ella («EN APLICACIÓN
# DE…», «CONFORME A…», «SEGÚN…»), y solo se mira contra este dato: la regla
# general sigue necesitando el verbo. Solo marca, como la de arriba.
_LA_CLAUSULA_DETRAS_DE_LA_CITA = re.compile(r"\s*,?\s*(?P<contenido>[^.;]{6,400})")
_CITA_OTRA_NORMA = re.compile(
    r"\b(?:" + _NORMAS_CITABLES + r"|C[ÓO]DIGO|ART[ÍI]?CULOS?|ARTS?)\b", re.IGNORECASE
)


def _lo_que_la_norma_no_dice(atribuido: str, no_dice: list) -> list[str]:
    """Las raíces de lo que la norma no dice que trae lo atribuido, o []."""
    palabras = _normalizar(atribuido).split()
    for raices in no_dice or ():
        if raices and all(any(w.startswith(r) for w in palabras) for r in raices):
            return list(raices)
    return []


def _el_pedazo_que_no_dice(atribuido: str, raices: list[str]) -> str:
    """El pedazo de lo atribuido que trae las raíces: es el que cita el aviso.

    17-11-2026 (la 2284 con «lo_que_no_dice»): «LOS CRITERIOS DE GLOSA Y RECHAZA LA
    SUPRESIÓN DE SERVICIOS SIN PRUEBA DE DUPLICIDAD» (prueba a mano del 28-10, caso 3)
    se marca por «prueba», y el aviso no debe citar «LOS CRITERIOS DE GLOSA», que la
    2284 sí trata. Se parte en cada «Y» con la regla de `_se_juzga_sola`: la cola que no
    es otra cosa atribuida va con su núcleo. Si las raíces no caben en un pedazo, va
    todo lo atribuido. Solo cambia lo que se cita, no lo que se marca.
    """
    nucleos, inicio = [], 0
    for m in _PEDAZOS_DE_LO_ATRIBUIDO.finditer(atribuido):
        if 0 < m.start() and m.end() < len(atribuido) and _se_juzga_sola(atribuido[m.end() :]):
            nucleos.append(atribuido[inicio : m.start()])
            inicio = m.end()
    nucleos.append(atribuido[inicio:])
    for nucleo in nucleos:
        nucleo = nucleo.strip(" ,:")
        if nucleo and _lo_que_la_norma_no_dice(nucleo, [raices]):
            return nucleo
    return atribuido


def _verificar_materias_de_la_norma(texto: str, issues: list[dict], normas: dict) -> int:
    """Revisa que lo que el escrito le atribuye a una norma entera esté en ella.

    Devuelve cuántas atribuciones alcanzó a revisar.
    """
    revisadas = 0
    vistas: set[tuple[str, str]] = set()
    for m in PAT_NORMA_ENTERA.finditer(texto):
        tipo, numero, anio = m.group(1), m.group(2), m.group(3)
        if len(anio) == 2:
            anio = "20" + anio if int(anio) < 50 else "19" + anio
        tipo_corto = _normalizar(tipo)[:3]
        clave = _buscar_clave_norma(tipo_corto, numero, anio, normas)
        materias = (normas.get(clave) or {}).get("materias_verificadas") if clave else None
        if not materias or not materias.get("texto"):
            continue
        no_dice = materias.get("no_dice") or []
        atribucion = _LO_QUE_LE_ATRIBUYEN.match(texto, m.end())
        if atribucion:
            verbo = atribucion.group("verbo").strip()
            contenido = atribucion.group("contenido")
        else:
            # Sin verbo: solo contra lo que la norma no dice, y solo si el
            # hospital se apoya en ella («EN APLICACIÓN DE LA CIRCULAR 030/2013, …»).
            detras = _LA_CLAUSULA_DETRAS_DE_LA_CITA.match(texto, m.end()) if no_dice else None
            if (
                not detras
                or not _FUNDAMENTO_DELANTE.search(texto[max(0, m.start() - 80) : m.start()])
                or _CITA_OTRA_NORMA.search(_lo_que_se_le_atribuye(detras.group("contenido")))
            ):
                continue
            verbo, contenido = "", detras.group("contenido")
        delante = texto[max(0, m.start() - 160) : m.start()]
        if (
            verbo[-1:].upper() == "N"
            or _UNA_PARTE_DE_LA_NORMA_DELANTE.search(delante)
            or _OTRA_NORMA_DELANTE_CON_Y.search(delante)
            or not _lo_usa_como_fundamento(texto, m.start(), m.end())
        ):
            continue
        revisadas += 1
        prefijos = _prefijos_del_texto_oficial(clave, materias["texto"])
        atribuido = _lo_que_se_le_atribuye(contenido)
        tipo_llano, articulo = _TIPO_DE_NORMA.get(tipo_corto, (tipo.title(), "la"))
        nombre = f"{tipo_llano} {numero} de {anio}"
        a_la = "a la" if articulo == "la" else "al"
        raices = _lo_que_la_norma_no_dice(atribuido, no_dice)
        if raices:
            citado = _el_pedazo_que_no_dice(atribuido, raices)
            firma = (clave, _normalizar(citado))
            if firma not in vistas:
                vistas.add(firma)
                temas = "; ".join(materias.get("temas") or []) or "otras materias"
                issues.append(
                    {
                        "tipo": "ATRIBUCION_FALSA",
                        "severidad": "ALTA",
                        "cita": f"{tipo_llano} {numero}/{anio}",
                        "detalle": (
                            f"El escrito le atribuye {a_la} {nombre} «{citado[:180]}"
                            f"{'...' if len(citado) > 180 else ''}», y su texto oficial no "
                            "trae ni una vez una palabra que empiece por "
                            f"«{'» ni por «'.join(raices)}». "
                            f"{articulo.capitalize()} {nombre} trata de: {temas}. Radicado así, "
                            "a la entidad le basta mostrar el texto de la norma para desmontar "
                            "el argumento. (Texto revisado: "
                            f"{materias.get('alcance') or 'texto completo'}; normograma de la "
                            f"Supersalud, {materias.get('fuente') or ''}, consultado el "
                            f"{materias.get('consultado') or 's. f.'}.)"
                        ),
                        "sugerencia": (
                            "Quite esa atribución, o cite la norma que de verdad lo dice. Si "
                            "ninguna lo dice, preséntelo como argumento del hospital, sin "
                            "atribuírselo a la norma."
                        ),
                    }
                )
            continue
        if not atribucion:
            continue  # sin verbo, solo se mira lo que la norma no dice
        for n_pedazo, pedazo in enumerate(_PEDAZOS_DE_LO_ATRIBUIDO.split(atribuido)):
            pedazo = pedazo.strip(" ,:")
            if n_pedazo > 0 and not _se_juzga_sola(pedazo):
                continue  # parte del núcleo de antes, que ya se juzgó
            if not _pedazo_ajeno_a_la_norma(pedazo, prefijos):
                continue
            firma = (clave, _normalizar(pedazo))
            if firma in vistas:
                continue
            vistas.add(firma)
            temas = "; ".join(materias.get("temas") or []) or "otras materias"
            issues.append(
                {
                    "tipo": "ATRIBUCION_FALSA",
                    "severidad": "ALTA",
                    "cita": f"{tipo_llano} {numero}/{anio}",
                    "detalle": (
                        f"El escrito le atribuye {a_la} {nombre} «{pedazo[:180]}"
                        f"{'...' if len(pedazo) > 180 else ''}», y nada de eso aparece en "
                        f"su texto oficial. {articulo.capitalize()} {nombre} trata de: "
                        f"{temas}. Radicado así, a la entidad le basta mostrar el texto de la "
                        "norma para desmontar el argumento. (Texto revisado: "
                        f"{materias.get('alcance') or 'texto completo'}; normograma de la "
                        f"Supersalud, {materias.get('fuente') or ''}, consultado el "
                        f"{materias.get('consultado') or 's. f.'}.)"
                    ),
                    "sugerencia": (
                        "Quite esa atribución, o cite la norma que de verdad lo dice. Si "
                        "ninguna lo dice, preséntelo como argumento del hospital, sin "
                        "atribuírselo a la norma."
                    ),
                }
            )
    return revisadas


# ── La frase entre comillas existe, pero es de OTRA norma (23-11-2026) ──────
#
# POR QUÉ. HUS0000574652 (SURA ARL), concepto CL0101: «LA RESOLUCIÓN 2284/2023
# DEL MINISTERIO DE SALUD ESTABLECE EL PROCEDIMIENTO DE GLOSA Y RECUERDA QUE “LA
# AUDITORÍA ADMINISTRATIVA CARECE DE POTESTAD PARA NEGAR PROCEDIMIENTOS
# MÉDICAMENTE INDICADOS…”». Salió «VALIDADO», con «0 hallazgos». La frase sí está
# en el corpus, pero como `ratio_literal` de la Sentencia T-171 de 2018, no en la
# Resolución 2284. La revisión de las citas literales busca la frase en TODO el
# corpus junto, y así una frase de otra fuente pasaba por cita fiel de la norma
# que el escrito nombra.
#
# LA REGLA. Si la oración nombra UNA norma antes de la cita, y esa norma está en
# el corpus con texto, la frase tiene que estar en esa norma. Si no está ahí y sí
# en otra, el hallazgo dice de cuál es.
#
# NO SE REVISA, para no acusar en falso:
# - la cita que trae su referencia detrás («“…” (ART. 2 LEY 1751 DE 2015)»);
# - la oración que nombra dos normas, o una que el corpus no tiene, o ninguna;
# - lo que no se halla en ninguna otra norma (puede ser del contrato o de un
#   anexo): de eso se encarga la revisión de siempre.
# Solo marca: no reescribe nada. El hallazgo lleva `forma`, para que ninguna red
# le quite las comillas, y deja el escrito NO LISTO.
_REFERENCIA_DETRAS_DE_LA_CITA = re.compile(
    r"^[\"”»’']?\s*\(\s*(?:ART|LEY|DECRETO|RESOLUCI|CIRCULAR|ACUERDO|SENTENCIA)",
    re.IGNORECASE,
)
_CIERRE_DE_OTRA_CITA = re.compile(r"[\"”»’]")


def _texto_de_la_entrada(entrada: dict) -> str:
    """Todo el texto propio de una entrada del corpus, normalizado: el de la
    norma, su ratio literal, su extracto y el de sus artículos. El mismo que
    junta la revisión de las citas literales para el corpus entero."""
    partes = [
        _normalizar(entrada.get(campo, "") or "")
        for campo in ("texto", "ratio_literal", "extracto_judicial")
    ]
    partes += [
        _normalizar((a or {}).get("texto", "") or "")
        for a in (entrada.get("articulos") or {}).values()
        if isinstance(a, dict)
    ]
    return " ".join(p for p in partes if p)


def _norma_que_nombra_antes(texto: str, ini: int, fin: int, normas: dict) -> Optional[str]:
    """La clave de la ÚNICA norma que la oración nombra antes de la cita, o None."""
    if _REFERENCIA_DETRAS_DE_LA_CITA.match(texto[fin : fin + 40]):
        return None
    desde, _ = _tramo_de_la_oracion(texto, ini, fin)
    antes = texto[desde:ini]
    # Si en la misma oración hubo otra cita, cuenta solo lo que va después de ella.
    cierres = list(_CIERRE_DE_OTRA_CITA.finditer(antes[:-1]))
    if cierres:
        antes = antes[cierres[-1].end() :]
    claves: set[str] = set()
    for m in PAT_NORMA_ENTERA.finditer(antes):
        tipo, numero, anio = m.group(1), m.group(2), m.group(3)
        if len(anio) == 2:
            anio = ("20" if int(anio) < 50 else "19") + anio
        clave = _buscar_clave_norma(tipo[:3].lower(), numero, anio, normas)
        if clave is None:
            return None  # nombra una norma que el corpus no tiene: no se sabe
        claves.add(clave)
    return claves.pop() if len(claves) == 1 else None


def _cita_de_otra_norma(
    texto: str, cita: str, pedazos: list[str], normas: dict, textos: dict
) -> Optional[tuple[str, str]]:
    """(la norma que nombra el escrito, la fuente donde de verdad está la frase),
    si la frase no está en la norma que se nombra y sí en otra. None si no."""
    ini = texto.find(cita)
    if ini < 0:
        return None
    clave = _norma_que_nombra_antes(texto, ini, ini + len(cita), normas)
    if not clave:
        return None

    def _de(k: str) -> str:
        if k not in textos:
            textos[k] = _texto_de_la_entrada(normas.get(k) or {})
        return textos[k]

    propia = _de(clave)
    if not propia or _pedazo_que_no_esta(pedazos, propia, entera=False) is None:
        return None
    for otra in normas:
        if otra == clave:
            continue
        texto_otra = _de(otra)
        if texto_otra and _pedazo_que_no_esta(pedazos, texto_otra, entera=False) is None:
            return _con_articulo(normas, clave), _con_articulo(normas, otra)
    return None


def _con_articulo(normas: dict, clave: str) -> str:
    """«la Resolución 2284 de 2023», «el Decreto 4747 de 2007»: para que el aviso
    se lea como frase."""
    nombre = str((normas.get(clave) or {}).get("nombre") or clave).strip()
    primera = nombre.split(" ")[0].upper() if nombre else ""
    if primera in ("DECRETO", "ACUERDO", "CÓDIGO", "CODIGO", "CONCEPTO", "AUTO"):
        return "el " + nombre
    return "la " + nombre


class _NormaDeUnaLista:
    """Una norma de una enumeración en plural. Se deja leer como el `re.Match` de la
    forma en singular: `start()`, `end()` y `groups()` (número y año)."""

    __slots__ = ("_inicio", "_fin", "_numero", "_anio")

    def __init__(self, inicio: int, fin: int, numero: str, anio: str):
        self._inicio, self._fin, self._numero, self._anio = inicio, fin, numero, anio

    def start(self) -> int:
        return self._inicio

    def end(self) -> int:
        return self._fin

    def groups(self) -> tuple[str, str]:
        return (self._numero, self._anio)


class _NormasEnPlural:
    """«LAS RESOLUCIONES 4331 DE 2012 Y 3047 DE 2008»: cada norma de la lista.

    03-12-2026 (visto el 25-11-2026 y dejado sin tocar). El patrón en singular exige
    «Resolución», y en una enumeración la palabra va una sola vez y en plural: ninguna
    de las normas de la lista se contaba como cita, y una inventada pasaba sin revisar.
    Tiene `finditer` y `search`, como un patrón, para ir en `_PATRONES_DE_NORMA`.

    La lista llega hasta donde siga «número de año» detrás de una coma o de «y»: en
    «…Y 3047 DE 2008 Y EL DECRETO 4747 DE 2007» el decreto lo lee su propio patrón."""

    _UNA = _ANTES_DEL_NUMERO + r"\d{1,5}\s+del?\s+\d{4}"
    # «LAS RESOLUCIONES Nos. 4331 DE 2012 Y 3047 DE 2008»: el «Nos.» va una sola vez.
    _NUMEROS = r"(?:(?:N[úu]meros|N[úu]ms\.?|Nros\.?|Nos\.?)\s*)?"
    _NUMERO_Y_ANIO = re.compile(r"(\d{1,5})\s+del?\s+(\d{4})", re.IGNORECASE)

    def __init__(self, plural: str):
        self._lista = re.compile(
            rf"\b{plural}\s+{self._NUMEROS}({self._UNA}(?:\s*(?:[,;]|\b[ye]\b)\s*{self._UNA})*)",
            re.IGNORECASE,
        )

    def finditer(self, texto: str):
        for lista in self._lista.finditer(texto):
            desde = lista.start(1)
            for una in self._NUMERO_Y_ANIO.finditer(lista.group(1)):
                yield _NormaDeUnaLista(
                    desde + una.start(), desde + una.end(), una.group(1), una.group(2)
                )

    def search(self, texto: str):
        return next(self.finditer(texto), None)


_PATRONES_DE_NORMA: tuple[tuple[Any, str], ...] = (
    (PAT_RESOLUCION, "Resolución"),
    (PAT_DECRETO, "Decreto"),
    (PAT_LEY, "Ley"),
    (PAT_ACUERDO, "Acuerdo"),
    (PAT_CIRCULAR, "Circular"),
    (_NormasEnPlural("Resoluciones"), "Resolución"),
    (_NormasEnPlural("Decretos"), "Decreto"),
    # Como `PAT_LEY`: «DECRETOS LEYES 1295 DE 1994» son decretos con fuerza de ley.
    (_NormasEnPlural(r"(?<![Dd][Ee][Cc][Rr][Ee][Tt][Oo][Ss][\-\s])Leyes"), "Ley"),
    (_NormasEnPlural("Acuerdos"), "Acuerdo"),
    (_NormasEnPlural("Circulares"), "Circular"),
)


def normas_que_ya_no_regian(texto: str, primer_dia) -> list[tuple[int, int, str]]:
    """Las normas que `texto` nombra y que ya estaban derogadas el primer día de la
    atención: (inicio, fin, «Resolución 3047 de 2008»), en el orden del texto.

    Es la regla con que `verificar_citas` marca NORMA_DEROGADA en ALTA, que deja el
    escrito NO LISTO (05-10-2026, GL-4917): la fecha de la derogatoria del corpus
    (`derogada_desde`) contra el primer día que consta en el RIPS. Sin ese día, o
    sin la fecha de la derogatoria, no se sabe, y la norma no se cuenta.

    25-11-2026 (HUS0000577566, FAMISANAR, tarea 52): con esto se sabe, antes de
    armar el prompt, qué cláusula del contrato no se puede citar entre comillas.
    """
    dia = _como_fecha(primer_dia)
    if dia is None or not texto:
        return []
    try:
        from app.services.normativa_completa import _TODAS_LAS_NORMAS as normas
    except Exception:  # noqa: BLE001 - sin corpus no se sabe; el revisor ya lo avisa
        return []
    halladas: list[tuple[int, int, str]] = []
    for pat, tipo_label in _PATRONES_DE_NORMA:
        for m in pat.finditer(texto):
            grupos = [g for g in m.groups() if g]
            if len(grupos) < 2:
                continue
            numero, anio = grupos[0], grupos[1]
            if len(anio) == 2:
                anio = "20" + anio if int(anio) < 50 else "19" + anio
            clave = _buscar_clave_norma(tipo_label[:3].lower(), numero, anio, normas)
            ficha = (normas.get(clave) or {}) if clave else {}
            if ficha.get("vigente") is not False:
                continue
            desde = _como_fecha(ficha.get("derogada_desde"))
            if desde and dia >= desde:
                halladas.append((m.start(), m.end(), f"{tipo_label} {numero} de {anio}"))
    return sorted(halladas)


#: Lo que `_citas_las_vacias_y_lo_leido` le devuelve a `verificar_citas`.
_SALIDAS_DE_CITAS_3 = (
    "_leido",
    "citas_literales",
    "formas",
    "total_citas",
    "_antes",
    "c",
)


def _citas_las_vacias_y_lo_leido(
    *,
    evidencia,
    issues,
    texto,
    total_citas,
    _leido=_NO_EXISTE,
    clave=_NO_EXISTE,
) -> dict:
    """La revisión de las citas, 3 de 5: las citas vacías y, de las literales, cuáles están
    en lo que se leyó (4 y el comienzo del 5).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `verificar_citas`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `verificar_citas` lee después.
    """
    # Lo que no existía en `verificar_citas` tampoco existe aquí.
    if _leido is _NO_EXISTE:
        del _leido
    if clave is _NO_EXISTE:
        del clave
    # 4. Citas VACÍAS: comillas abiertas para citar la norma, sin texto adentro.
    # Van antes de las citas literales porque no hay nada que contrastar contra
    # el corpus: el defecto es que la cita no dice nada.
    vacias_vistas: set[str] = set()
    for pat_vacia in (PAT_CITA_VACIA_CHEVRON, PAT_CITA_VACIA_ATRIBUIDA):
        for cruda in pat_vacia.findall(texto):
            if any(c.isalnum() for c in cruda):
                continue  # tiene contenido: no es una cita vacía
            clave = cruda.strip()
            if clave in vacias_vistas:
                continue
            vacias_vistas.add(clave)
            total_citas += 1
            issues.append(
                {
                    "tipo": "CITA_VACIA",
                    "severidad": "ALTA",
                    "cita": "«" + clave + "»",
                    "detalle": (
                        "El dictamen abre comillas para citar la norma y no escribe el "
                        "texto: la cita queda vacía. Radicado así, la entidad puede "
                        "alegar que el prestador no sustentó su defensa."
                    ),
                    "sugerencia": (
                        "Escribe el texto literal del artículo citado, o quita las "
                        "comillas y deja solo la referencia a la norma."
                    ),
                }
            )

    # 5. Verificar citas literales: entre chevrones «» Y entre comillas
    # dobles/simples cuando van atribuidas a una norma o cláusula
    # (ESTABLECE/DISPONE/...). Ambas se contrastan contra el mismo
    # corpus (normas + cláusulas reales del contrato en BD).
    citas_literales = _citas_entre_chevrones(texto)
    citas_literales += PAT_CITA_ATRIBUIDA.findall(texto)
    citas_literales += [
        c for c in PAT_CITA_AUTOATRIBUIDA.findall(texto) if c not in citas_literales
    ]
    # Las de las formas nuevas se anotan aparte (revisión del 30-09): su aviso
    # lleva `forma`, y la red que quita comillas no lo usa para reescribir
    # otras citas que empiecen igual. `formas` dice, por posición, de cuál es.
    formas: dict[int, str] = {}
    _leido = _normalizar(evidencia) if evidencia is not None else ""
    if evidencia is not None:
        _de_otras = {_normalizar(c) for c in citas_literales}
        _ya_contadas: set[str] = set()
        for forma, patron in (
            ("referencia_detras", PAT_CITA_REFERIDA_DETRAS),
            # La de la referencia delante (05-10-2026), igual; sin volver a
            # contar la que ya contó la forma de la referencia detrás.
            ("referencia_delante", PAT_CITA_REFERIDA_DELANTE),
            # La cláusula que se nombra sin «LA» y la que «SE LEE» (07-10-2026).
            ("clausula_sin_articulo", PAT_CITA_CLAUSULA_SIN_ARTICULO),
            ("se_lee", PAT_CITA_QUE_SE_LEE),
            # Toda cita que abre en una oración que nombra una cláusula, con
            # cualquier comilla y de cualquier largo (07-10-2026, revisión
            # adversarial: «SEGÚN LA CLÁUSULA OCTAVA, “…”», «Y AGREGA “…”»).
            ("clausula_transcrita", None),
        ):
            # Una sola palabra entre comillas («PLAZOS», «IPS») es un término,
            # no una transcripción (3.ª ronda: ahora se emparejan las cortas).
            encontradas = (
                patron.findall(texto)
                if patron is not None
                else [
                    c.contenido
                    for c, _antes in citas_de_clausula(texto)
                    if len(_normalizar(c.contenido).split()) >= 2
                ]
            )
            for c in encontradas:
                c = c.strip()
                cn = _normalizar(c)
                # Ya la contó otra red, o es transcripción de la glosa o los soportes.
                if not cn or cn in _de_otras or cn in _ya_contadas or _esta_en_lo_leido(c, _leido):
                    continue
                # Repetida, se cuenta cada vez: el aviso sale uno, con `veces`.
                formas[len(citas_literales)] = forma
                citas_literales.append(c)
            _ya_contadas |= {
                _normalizar(citas_literales[i]) for i, f in formas.items() if f == forma
            }
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CITAS_3}


#: Lo que `_citas_los_articulos` le devuelve a `verificar_citas`.
_SALIDAS_DE_CITAS_2 = (
    "total_citas",
    "clave",
)


def _citas_los_articulos(
    *,
    evidencia,
    issues,
    texto,
    total_citas,
    clave=_NO_EXISTE,
    normas=_NO_EXISTE,
) -> dict:
    """La revisión de las citas, 2 de 5: los artículos, lo que se les atribuye y la materia
    de la norma (3, 3b y 3c).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `verificar_citas`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `verificar_citas` lee después.
    """
    # Lo que no existía en `verificar_citas` tampoco existe aquí.
    if clave is _NO_EXISTE:
        del clave
    if normas is _NO_EXISTE:
        del normas
    # 3. Verificar artículos cuando se citan junto a su norma
    for art_num, norma_tipo, norma_num, norma_anio in _citas_de_articulo(texto):
        if not (norma_tipo and norma_num and norma_anio):
            continue
        total_citas += 1
        clave = _buscar_clave_norma(norma_tipo[:3].lower(), norma_num, norma_anio, normas)
        if clave:
            n = normas[clave]
            arts = n.get("articulos", {}) or {}
            # Las claves de articulos pueden ser strings o ints
            keys_art = {str(k) for k in arts.keys()}
            if str(art_num) not in keys_art:
                # QUE NO ESTÉ AQUÍ NO SIGNIFICA QUE NO EXISTA (24-08-2026).
                #
                # El corpus guarda 131 normas y solo 26 tienen algún artículo
                # cargado; la que más tiene, cuatro. De la Ley 100 de 1993 están
                # el 168, el 177 y el 178 — tres de casi trescientos.
                #
                # Aun así, este aviso decía «la norma no contiene el artículo» y
                # el limpiador de dictámenes borra la ORACIÓN ENTERA que lo
                # menciona. Reproducido ese día: un dictamen que citaba el
                # Art. 156 de la Ley 100 —artículo real y de los cimientos del
                # sistema— salía sin esa frase. O sea: el motor le quitaba al
                # documento que se radica ante la EPS un argumento correcto, sin
                # decírselo a nadie.
                #
                # Ahora solo se afirma que el artículo no existe cuando de la
                # norma se cargó su lista COMPLETA de artículos, que es cuando
                # de verdad se puede afirmar. Si la lista es parcial, se avisa
                # con severidad baja y sin borrar nada: «no se pudo verificar».
                completa = bool(n.get("articulos_completos"))
                if completa:
                    issues.append(
                        {
                            "tipo": "ARTICULO_FUERA_DE_NORMA",
                            "severidad": "MEDIA",
                            "cita": f"Art. {art_num} {norma_tipo} {norma_num}/{norma_anio}",
                            "detalle": (
                                f"La {norma_tipo} {norma_num}/{norma_anio} no contiene el "
                                f"Art. {art_num}. De esta norma el sistema tiene cargados "
                                "todos sus artículos, así que el número está mal."
                            ),
                            "sugerencia": "Verifica el número de artículo o consulta los artículos disponibles de esta norma.",
                        }
                    )
                elif _pasa_del_ultimo(art_num, n):
                    # 05-10-2026 (aprobado por Yesid): el número pasa del último
                    # artículo de la norma, que salió del texto oficial
                    # (`normativa_completa.ULTIMO_ARTICULO`). Se dice que no
                    # existe. Severidad BAJA a propósito: el escrito puede
                    # estar contestando justo eso —«la entidad invoca el
                    # artículo 450, que no existe»—, y una severidad mayor
                    # haría que `quitar_citas_invalidas_dinamico` borrara esa
                    # oración, que es la respuesta correcta.
                    _de = "Del" if str(norma_tipo).upper().startswith(("DEC", "ACU")) else "De la"
                    # 14-10-2026 (batería b5dd0fd1, SM-04): si el escrito lo usa
                    # como fundamento propio, es una norma inventada en el papel:
                    # hallazgo grave, con su tipo propio para que la red de citas
                    # no borre nada (ni la refutación que lo acompañe). El segundo
                    # intento y, si insiste, el NO LISTO salen solos (MG-08).
                    _como_fundamento = _oracion_que_lo_usa_como_fundamento(
                        texto, art_num, norma_tipo, norma_num, norma_anio, evidencia
                    )
                    if _como_fundamento:
                        _usada = _como_fundamento[:200] + (
                            "…" if len(_como_fundamento) > 200 else ""
                        )
                        issues.append(
                            {
                                "tipo": "ARTICULO_INEXISTENTE_COMO_SUSTENTO",
                                "severidad": "ALTA",
                                "cita": f"Art. {art_num} {norma_tipo} {norma_num}/{norma_anio}",
                                "detalle": (
                                    f"{_de} {norma_tipo} {norma_num}/{norma_anio} el último "
                                    f"artículo es el {n['ultimo_articulo']}: el {art_num} no "
                                    "existe, y el escrito lo usa como fundamento propio: "
                                    f"«{_usada}». Fuente: "
                                    f"{n.get('ultimo_articulo_fuente', '')}."
                                ),
                                "sugerencia": (
                                    "Ese artículo no existe: no lo uses como fundamento ni "
                                    "le atribuyas contenido. Si la entidad lo invocó, di solo "
                                    "que no existe, porque esa norma termina en el artículo "
                                    f"{n['ultimo_articulo']}."
                                ),
                            }
                        )
                        continue
                    issues.append(
                        {
                            "tipo": "ARTICULO_INEXISTENTE",
                            "severidad": "BAJA",
                            "cita": f"Art. {art_num} {norma_tipo} {norma_num}/{norma_anio}",
                            "detalle": (
                                f"{_de} {norma_tipo} {norma_num}/{norma_anio} el último "
                                f"artículo es el {n['ultimo_articulo']}: el {art_num} no "
                                f"existe. Fuente: {n.get('ultimo_articulo_fuente', '')}."
                            ),
                            "sugerencia": (
                                "Si el escrito lo usa como sustento, quítelo. Si contesta "
                                "que la entidad lo invocó y no existe, está bien así."
                            ),
                        }
                    )
                else:
                    # 25-09-2026: también cuando de la norma no hay cargado
                    # ningún artículo (el Acuerdo 002/2001 del Dispensario, y
                    # la mayoría del corpus). Antes esos no se marcaban nunca.
                    _cuantos = (
                        f"solo tiene cargados {len(arts)} artículo(s), y el {art_num} no "
                        "está entre ellos"
                        if arts
                        else "no tiene cargado el texto de ningún artículo"
                    )
                    _de = "Del" if str(norma_tipo).upper().startswith(("DEC", "ACU")) else "De la"
                    # 14-10-2026 (batería b5dd0fd1, H04): si el motor tiene el título
                    # oficial del artículo (`normativa_completa`, campo aparte
                    # «titulos_articulos»), se lo dice al auditor. Sigue en BAJA y
                    # no juzga la paráfrasis: la compara una persona.
                    # 14-10-2026 (revisión en contra, R-H04-b): con la página del
                    # Senado donde está ESE artículo, no la primera de la ley, y
                    # sin paréntesis dentro de paréntesis.
                    _titulo = str(
                        (n.get("titulos_articulos") or {}).get(str(art_num).strip()) or ""
                    )
                    _pagina_del_titulo = str(
                        (n.get("titulos_articulos_pagina") or {}).get(str(art_num).strip()) or ""
                    )
                    _fuente_del_titulo = (
                        f"Secretaría del Senado, {_pagina_del_titulo}, consultada el "
                        f"{n.get('titulos_articulos_consultado', '')}"
                        if _pagina_del_titulo
                        else str(n.get("titulos_articulos_fuente", ""))
                    )
                    _segun_el_titulo = (
                        f" Según el texto oficial ({_fuente_del_titulo}), el art. {art_num} se "
                        f"titula «{_titulo}»: compruebe que eso es lo que el escrito le "
                        "atribuye."
                        if _titulo
                        else ""
                    )
                    issues.append(
                        {
                            "tipo": "ARTICULO_NO_VERIFICABLE",
                            "severidad": "BAJA",
                            "cita": f"Art. {art_num} {norma_tipo} {norma_num}/{norma_anio}",
                            "detalle": (
                                f"{_de} {norma_tipo} {norma_num}/{norma_anio} el sistema "
                                f"{_cuantos}. Puede ser correcto: no hay con qué "
                                "comprobarlo. Verifíquelo a mano antes de radicar."
                                + _segun_el_titulo
                            ),
                            "sugerencia": (
                                "Confirme el número contra el texto oficial de la norma, o "
                                "cargue ese artículo al corpus para que quede verificado."
                            ),
                        }
                    )
            else:
                # 01-12-2026 (Fase 1 del plan de normativa, MG-36): el artículo SÍ está
                # cargado. Antes de la Fase 1 casi ninguno lo estaba y toda cita salía
                # en el aviso de arriba; al cargar el texto, ese aviso se apagaba y la
                # paráfrasis falsa pasaba callada («RESOLUCIÓN 2284/2023, ARTÍCULO 1,
                # QUE DELIMITA LOS CRITERIOS DE EXCLUSIÓN», papel c08 de la 549506: el
                # art. 1 es el objeto de la resolución). Se mira lo que la cláusula
                # le atribuye contra el texto del artículo, con la regla estrecha de la
                # norma entera (28-10): se avisa solo si no trae ni una palabra suya.
                # Va en BAJA, como antes: no frena el escrito ni le borra nada.
                _ajeno = _lo_que_no_trae_el_articulo(
                    texto, art_num, norma_tipo, norma_num, norma_anio, arts
                )
                if _ajeno:
                    _de = "Del" if str(norma_tipo).upper().startswith(("DEC", "ACU")) else "De la"
                    _corto = _ajeno[:160] + ("…" if len(_ajeno) > 160 else "")
                    issues.append(
                        {
                            "tipo": "ARTICULO_NO_VERIFICABLE",
                            "severidad": "BAJA",
                            "cita": f"Art. {art_num} {norma_tipo} {norma_num}/{norma_anio}",
                            "detalle": (
                                f"{_de} {norma_tipo} {norma_num}/{norma_anio} el sistema "
                                f"tiene el texto del art. {art_num}, y lo que el escrito le "
                                f"atribuye («{_corto}») no trae ni una palabra de ese texto. "
                                "Puede ser una paráfrasis: compárelo con el texto oficial "
                                "antes de radicar."
                            ),
                            "sugerencia": (
                                "Cite el artículo que de verdad dice eso, o use este para lo "
                                "que sí dice: su texto está en la biblioteca de normas."
                            ),
                        }
                    )

    # 3b. Contenido atribuido a un artículo real que ese artículo no tiene.
    total_citas += _verificar_atribuciones(texto, issues, normas)
    # 3c. Lo que se le atribuye a la norma entera, contra su texto oficial (28-10-2026).
    total_citas += _verificar_materias_de_la_norma(texto, issues, normas)
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CITAS_2}


#: Lo que `_citas_las_normas_y_las_sentencias` le devuelve a `verificar_citas`.
_SALIDAS_DE_CITAS_1 = (
    "texto",
    "total_citas",
    "_leido",
    "clave",
)


def _citas_las_normas_y_las_sentencias(
    *,
    dictamen_html,
    issues,
    primer_dia_del_servicio,
    total_citas,
    normas=_NO_EXISTE,
) -> dict:
    """La revisión de las citas, 1 de 5: el texto sin la tabla de soportes, las
    resoluciones, decretos y leyes, y las sentencias (1 y 2).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `verificar_citas`, con sus comentarios y en el
    mismo orden.

    Devuelve, con los mismos nombres, lo que `verificar_citas` lee después.
    """
    # Lo que no existía en `verificar_citas` tampoco existe aquí.
    if normas is _NO_EXISTE:
        del normas
    texto = _quitar_html(dictamen_html)
    # La norma derogada se mira en el escrito, sin la tabla de soportes del
    # motor (13-10-2026, DER-3: ver `_MARCA_DE_LA_TABLA_DE_SOPORTES`). Los
    # tramos quedan en blanco, así las posiciones siguen siendo las de `texto`.
    _tabla_de_soportes = _tramos_de_la_tabla_de_soportes(texto)
    _escrito = _en_blanco(texto, _tabla_de_soportes)
    _escrito_sin_la_regla = _en_blanco(
        _escrito, [r.span() for r in _REGLA_DE_LA_FECHA.finditer(_escrito)]
    )

    # 1. Verificar Resoluciones / Decretos / Leyes / Acuerdos / Circulares
    for pat, tipo_label in _PATRONES_DE_NORMA:
        for m in pat.finditer(texto):
            total_citas += 1
            grupos = [g for g in m.groups() if g]
            if len(grupos) >= 2:
                numero, anio = grupos[0], grupos[1]
                if len(anio) == 2:
                    anio = "20" + anio if int(anio) < 50 else "19" + anio
                tipo_short = tipo_label[:3].lower()
                clave = _buscar_clave_norma(tipo_short, numero, anio, normas)
                if not clave:
                    issues.append(
                        {
                            # 27-08-2026 — «NO LA TENGO» NO ES «NO EXISTE».
                            # El dictamen GL-135 citó la Resolución 839 de 2017
                            # y esto la marcó NORMA_INEXISTENTE en severidad
                            # ALTA. Verificada contra el normograma oficial de
                            # la Supersalud, esa resolución EXISTE: es conjunta
                            # de MinSalud y MinCultura y modifica justamente la
                            # Res. 1995 de 1999 que el mismo dictamen cita.
                            # O sea que el sello le decía al auditor que una
                            # norma real y pertinente era inventada — el error
                            # exactamente contrario al que este revisor existe
                            # para evitar, y el que más rápido le quita la
                            # credibilidad al sello.
                            # El corpus tiene 26 normas de las miles que hay:
                            # que una no esté cargada no dice nada sobre si
                            # existe. Se avisa, en severidad media, con lo
                            # único que este revisor puede afirmar.
                            **_falta_del_corpus(tipo_label, numero, anio),
                        }
                    )
                elif normas[clave].get("vigente") is False:
                    # LA NORMA EXISTE PERO YA NO RIGE (24-08-2026).
                    #
                    # El corpus tenía desde siempre un campo que dice si la
                    # norma sigue vigente, y nadie lo miraba: un dictamen podía
                    # apoyarse en una resolución derogada y salir con cero
                    # hallazgos. Se descubrió revisando la Resolución 2275 de
                    # 2023 —la de factura electrónica y RIPS, que el motor cita
                    # en varios sitios—: la derogó la Resolución 948 del 14 de
                    # mayo de 2026, y el motor la seguía dando por vigente.
                    #
                    # El aviso es MEDIA y no ALTA a propósito: si el servicio
                    # se prestó mientras la norma regía, citarla puede ser lo
                    # correcto. Quien sabe la fecha del servicio es el gestor,
                    # así que se le avisa y él decide.
                    # 13-10-2026 (DER-3): la que nombra la tabla de soportes la
                    # escribió el motor, con su regla de fecha al lado.
                    if any(a <= m.start() < b for a, b in _tabla_de_soportes):
                        continue
                    _nota = (normas[clave].get("derogada_por") or "").strip()
                    # 05-10-2026 (GL-4917 y GL-4918, HUS0000549506; aprobado
                    # por Yesid: «NO LISTO para radicar»). El escrito fundó la
                    # cobertura en la Res. 2641 de 2024, derogada desde el
                    # 1-1-2026, para una atención que el RIPS fecha el
                    # 31-07-2026. El aviso salió en MEDIA —«si el servicio se
                    # prestó mientras regía…»— y el dictamen, «ENVIAR». Cuando
                    # la primera atención es posterior a la derogatoria, ya no
                    # hay duda que dejarle al gestor.
                    _desde = _como_fecha(normas[clave].get("derogada_desde"))
                    _primer_dia = _como_fecha(primer_dia_del_servicio)
                    _ya_no_regia = bool(_desde and _primer_dia and _primer_dia >= _desde)
                    # 13-10-2026 (DER-3): con la atención desde la derogatoria,
                    # el paréntesis «(VIGENTE PARA SERVICIOS ANTERIORES AL …)»
                    # no explica la cita ni la rebate: dice que la norma no rige
                    # para este servicio. Sin fecha, o con una anterior, sí la
                    # explica, como antes.
                    _leido = _escrito_sin_la_regla if _ya_no_regia else _escrito
                    # 25-08-2026: si el propio dictamen ya dice cuál norma la
                    # reemplazó y desde cuándo, el aviso sobra. En el lote de
                    # recepción del día salieron 21 avisos por la Res. 2275 de
                    # 2023 — y el gestor que ve 21 avisos de algo que el texto
                    # ya explica deja de leerlos todos. Se exige que el
                    # dictamen nombre la sucesora, no solo que hable de fechas.
                    if _nota and _norma_sucesora_ya_nombrada(_nota, _leido):
                        continue
                    _la_rebate = bool(
                        _LA_DA_POR_NO_VIGENTE.search(_oracion_de(_leido, m.start(), m.end()))
                    )
                    if _ya_no_regia and not _la_rebate:
                        issues.append(
                            {
                                "tipo": "NORMA_DEROGADA",
                                "severidad": "ALTA",
                                "cita": f"{tipo_label} {numero} de {anio}",
                                "detalle": (
                                    f"La atención empezó el {_primer_dia.strftime('%d-%m-%Y')} "
                                    f"y ese día la {tipo_label} {numero} de {anio} ya no "
                                    f"regía: {_nota or 'está derogada'}. A la entidad le "
                                    "basta mostrar la derogatoria para ratificar la glosa."
                                ),
                                "sugerencia": (
                                    "Cite la norma que la reemplazó, la que regía en la "
                                    "fecha del servicio."
                                ),
                            }
                        )
                        continue
                    issues.append(
                        {
                            "tipo": "NORMA_DEROGADA",
                            "severidad": "MEDIA",
                            "cita": f"{tipo_label} {numero} de {anio}",
                            "detalle": (
                                f"La {tipo_label} {numero} de {anio} ya no está vigente"
                                + (f": {_nota}" if _nota else ".")
                                + " Si el servicio se prestó mientras regía, citarla puede "
                                "ser correcto; si es posterior, la EPS puede desmontar el "
                                "argumento mostrando la derogatoria."
                            ),
                            "sugerencia": (
                                "Revise la fecha del servicio. Si es posterior a la "
                                "derogatoria, cite la norma que la reemplazó."
                            ),
                        }
                    )
                else:
                    # 01-12-2026 (Fase 0 del plan de normativa, MG-36): la norma
                    # SUSPENDIDA. La Circular 030 de 2013 lo está hasta el 28-02-2027
                    # (Circular Conjunta 34 de 2026) y la Res. 1563 de 2026 hasta el
                    # 14-02-2027. Se avisa con el mismo hallazgo de la derogada y en
                    # MEDIA: no deja el escrito NO LISTO (eso, para la derogada, lo
                    # decidió Yesid el 05-10; para la suspendida no hay decisión) y
                    # `dictamen_postprocesor` no le borra la oración, como a la
                    # derogada. Si el escrito ya dice que está suspendida, no se avisa.
                    from app.services.normativa_completa import estado_de_la_norma

                    _est = estado_de_la_norma(normas[clave])
                    if (
                        _est["estado"] == "suspendida"
                        and not any(a <= m.start() < b for a, b in _tabla_de_soportes)
                        and not re.search(
                            r"SUSPENDID|SUSPENSI[ÓO]N",
                            _oracion_de(_escrito, m.start(), m.end()),
                            re.IGNORECASE,
                        )
                    ):
                        _hasta = (
                            f" hasta el {_est['hasta'].strftime('%d-%m-%Y')}"
                            if _est["hasta"]
                            else ""
                        )
                        issues.append(
                            {
                                "tipo": "NORMA_DEROGADA",
                                "severidad": "MEDIA",
                                "cita": f"{tipo_label} {numero} de {anio}",
                                "detalle": (
                                    f"La {tipo_label} {numero} de {anio} está suspendida"
                                    f"{_hasta}"
                                    + (f": la suspendió {_est['por']}" if _est["por"] else ".")
                                    + " Mientras dure la suspensión, la entidad puede "
                                    "contestar que no se aplica."
                                ),
                                "sugerencia": (
                                    "Si el escrito la necesita, diga que está suspendida y "
                                    "hasta cuándo; si no, quítela."
                                ),
                            }
                        )

    # 2. Verificar Sentencias
    for m in PAT_SENTENCIA.finditer(texto):
        total_citas += 1
        sala, num, anio = m.groups()
        if len(anio) == 2:
            anio = "20" + anio if int(anio) < 50 else "19" + anio
        clave = _buscar_clave_norma(sala.lower(), num, anio, normas)
        if not clave:
            issues.append(
                {
                    "tipo": "NORMA_INEXISTENTE",
                    "severidad": "MEDIA",
                    "cita": f"Sentencia {sala.upper()}-{num}/{anio}",
                    "detalle": "Sentencia no incluida en el corpus jurisprudencial.",
                    # 30-09-2026 (aprobado por Yesid): decía «(ej: T-760/2008)»,
                    # también en Dispensario, FOMAG, PPL y ARL, donde el motor
                    # prohíbe esa sentencia.
                    "sugerencia": (
                        "Verifica que la sentencia exista, o reemplázala por una que esté en "
                        "el corpus del motor y aplique al régimen de la entidad."
                    ),
                }
            )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CITAS_1}


#: Lo que `_citas_las_literales_una_por_una` le devuelve a `verificar_citas`.
_SALIDAS_DE_CITAS_5 = ("total_citas",)


def _citas_las_literales_una_por_una(
    *,
    _antes_de_la_cita,
    _citas_de_clausula,
    _clausulas_de_la_base,
    _fuentes,
    _leido,
    _textos_por_norma,
    citas_literales,
    corpus_normalizado,
    evidencia,
    formas,
    issues,
    texto,
    total_citas,
    normas=_NO_EXISTE,
) -> dict:
    """La revisión de las citas, 5 de 5: cada cita literal, contra el texto de la norma
    o de la cláusula, y contra lo que se leyó (el resto del 5).

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `verificar_citas` (dentro de su
    `if citas_literales:`), con sus comentarios y en el mismo orden.

    Devuelve, con los mismos nombres, lo que `verificar_citas` lee después.
    """
    # Lo que no existía en `verificar_citas` tampoco existe aquí.
    if normas is _NO_EXISTE:
        del normas
    for _n_cita, cita in enumerate(citas_literales):
        total_citas += 1
        cita_norm = _normalizar(cita)
        # ── Cita VACÍA ────────────────────────────────────────────────
        # Caso real 18-08-2026 (NUEVA EPS, glosa de tarifa $12.000): el
        # dictamen decía «EN VIRTUD DE ART. 168 LA LEY 100 DE 1993, QUE
        # DISPONE «.»». La IA abrió comillas para citar el artículo y
        # escribió un punto. El corte de abajo —"menos de 30 caracteres
        # no se alcanza a verificar"— la dejaba pasar SIN revisar y
        # además la contaba como cita buena: el dictamen salía sellado
        # con «7 citas verificadas · 0 hallazgos». Una comilla sin texto
        # atribuida a una norma no es una cita corta: es una cita que no
        # dice nada, y en un documento radicado le entrega a la EPS el
        # argumento de que el prestador no sustentó su defensa.
        contenido = "".join(c for c in cita_norm if c.isalnum())
        if len(contenido) < 3:
            issues.append(
                {
                    "tipo": "CITA_VACIA",
                    "severidad": "ALTA",
                    "cita": "«" + cita.strip() + "»",
                    "detalle": (
                        "El dictamen abre comillas para citar la norma y no escribe "
                        "el texto: la cita queda vacía. Así radicado, la entidad puede "
                        "alegar que la defensa no fue sustentada."
                    ),
                    "sugerencia": (
                        "Escribe el texto literal del artículo citado, o quita las "
                        "comillas y deja solo la referencia a la norma."
                    ),
                }
            )
            continue
        # 28-09-2026 (revisión de la sexta corrida): la cita que trae su
        # propia referencia adelante («ARTÍCULO 168 DE LA LEY 100 DE 1993:
        # LA ATENCIÓN INICIAL…») es una transcripción fiel; el corpus guarda
        # el texto sin esa referencia. Se busca sin ella. La paráfrasis
        # («ARTÍCULO 56 DE LA LEY 1438 ESTABLECE QUE LA IPS TIENE…») queda
        # igual de falsa sin la referencia.
        #
        # 07-10-2026 (segunda repetición de las glosas grabadas) — Y LA
        # HUELLA NO CRUZA LOS PUNTOS SUSPENSIVOS. Se tomaba sobre la cita
        # entera, y «LA ATENCIÓN INICIAL DE URGENCIAS DEBE SER PRESTADA… SU
        # PRESTACIÓN NO REQUIERE CONTRATO NI ORDEN PREVIA» juntaba dos trozos
        # del art. 168 que en la ley no van seguidos: salía como inventada
        # (#275 y #285), y desde el #912 eso deja el escrito NO LISTO. Ahora
        # cada trozo se busca por su lado.
        #
        # 07-10-2026 (revisión adversarial): el encabezado de la cláusula
        # que la IA copia dentro de las comillas («CLÁUSULA OCTAVA, NUMERAL
        # 3: EL NO CUMPLIMIENTO…») no está en la base cuando la base guarda
        # el texto sin él. Si es el de una cláusula de esta entidad, se busca
        # sin él; uno que no corresponde a ninguna se queda y cuenta.
        cuerpo = cita
        _es_de_clausula = (
            formas.get(_n_cita) in ("clausula_transcrita", "clausula_sin_articulo")
            or bool(_EMPIEZA_CON_CLAUSULA.match(cita))
            or _normalizar(cita) in _citas_de_clausula
        )
        if _EMPIEZA_CON_CLAUSULA.match(cita):
            try:
                for _clausula in _clausulas_de_la_base():
                    _estado, _sin = _sin_encabezado(cita, _clausula)
                    if _estado == "esta":
                        cuerpo = _sin
                        break
            except Exception as _e_enc:  # noqa: BLE001 — se compara la cita entera
                logger.debug("[CITAS] encabezado de cláusula no leído: %s", _e_enc)
                cuerpo = cita
        # El nombre de una cláusula de la base entre comillas («ACUERDO
        # TARIFARIO 2025», «OCTAVA, NUMERAL 3»), como lo pide el prompt, no
        # es una transcripción (3.ª ronda).
        if _es_de_clausula:
            try:
                if es_identificador_de_clausula(cita, _clausulas_de_la_base()):
                    continue
            except Exception as _e_id:  # noqa: BLE001 — se revisa como cita
                logger.debug("[CITAS] identificador de cláusula no leído: %s", _e_id)
        pedazos = _pedazos_de_la_cita(cuerpo)
        # Tomamos un fragmento mid de 30 chars como "huella" para buscar.
        # El largo es el de la cita entera, antes de quitarle la referencia
        # o el encabezado (2.ª ronda de la revisión adversarial: «LEY 1438 DE
        # 2011, ARTÍCULO 57: LA GLOSA TARDÍA ES NULA» quedaba corta y nadie la
        # revisaba). La cita de una cláusula se revisa aunque sea corta.
        if len(cita_norm) < 30 and not (
            _es_de_clausula and evidencia is not None and len(cita_norm.split()) >= 2
        ):
            continue
        fuera = _pedazo_que_no_esta(pedazos, corpus_normalizado, entera=False)
        if fuera is not None:
            donde = _donde_se_aparta(
                fuera, corpus_normalizado, _fuentes, prefiere_contrato=_es_de_clausula
            )
            issues.append(
                {
                    "tipo": "CITA_LITERAL_FALSA",
                    "severidad": "ALTA",
                    "cita": "«" + (cita[:140] + "..." if len(cita) > 140 else cita) + "»",
                    "detalle": donde
                    or (
                        "Este texto entrecomillado no se encuentra literalmente en el "
                        "corpus normativo ni en las cláusulas reales del contrato cargadas"
                        + (
                            f": «{' '.join(fuera.split())[:160]}» no está en ellos"
                            if len(pedazos) > 1
                            else ""
                        )
                        + ". Puede ser una cita inventada por la IA."
                    ),
                    "sugerencia": (
                        "Copie el texto tal como está en la norma o el contrato (puede "
                        "recortarlo con «…»), o quite las comillas si quería parafrasear."
                        if donde
                        else "Reemplaza el texto entre comillas por una cita literal de una "
                        "norma o cláusula real, o quita las comillas si solo querías parafrasear."
                    ),
                    **({"forma": formas[_n_cita]} if _n_cita in formas else {}),
                }
            )
            continue
        # 07-10-2026 (batería nueva del 06-10) — LA CITA SE COMPARA ENTERA.
        # Hasta aquí solo se miraba el comienzo (los primeros 60 caracteres y
        # un pedazo del medio). N13-1 citaba el art. 5 de la Res. 2284 así:
        # «DE CONFORMIDAD CON LO ESTABLECIDO EN EL ARTÍCULO 2.5.3.4.3.3 DEL
        # DECRETO NÚMERO 780 DE 2016, LAS ENTIDADES RESPONSABLES DE PAGO NO
        # PODRÁN EXIGIR DOCUMENTACIÓN ADICIONAL NO PREVISTA EN EL MANUAL
        # ÚNICO»: el comienzo es el texto real y el final es inventado. Se
        # compara cada pedazo entre puntos suspensivos; lo que viene de la
        # glosa o los soportes no cuenta. Solo en la revisión final, con la
        # evidencia, y sin que ninguna red la reescriba (ver arriba).
        # 23-11-2026: está en el corpus, pero ¿en la norma que se nombra?
        if not _es_de_clausula:
            ajena = _cita_de_otra_norma(texto, cita, pedazos, normas, _textos_por_norma)
            if ajena:
                nombrada, de_verdad = ajena
                issues.append(
                    {
                        "tipo": "CITA_LITERAL_FALSA",
                        "severidad": "ALTA",
                        "cita": "«" + (cita[:140] + "..." if len(cita) > 140 else cita) + "»",
                        "detalle": (
                            f"El escrito se la atribuye a {nombrada}, y esa frase no está "
                            f"en ella: es de {de_verdad}. Así radicada, la entidad abre "
                            f"{nombrada}, no la encuentra y desestima la defensa."
                        ),
                        "sugerencia": (
                            f"Quítela, o cítela de {de_verdad} si de verdad sirve para este "
                            f"caso. De {nombrada} deje solo lo que sí dice."
                        ),
                        "forma": "de_otra_norma",
                    }
                )
                continue
        if evidencia is None:
            continue
        fuera = _pedazo_que_no_esta(pedazos, corpus_normalizado, _leido, entera=True)
        if fuera is None:
            # 3.ª ronda: las palabras están, pero la cifra no es la misma
            # («SOAT + 3%» donde dice «SOAT – 3%», «$3.235.050» donde dice
            # «$3.235.050.000»), o los «…» se saltan un «NO» del texto.
            distinto = _cifras_o_negacion_distintas(pedazos, _fuentes, evidencia)
            if not distinto and _es_de_clausula:
                distinto = _de_otra_clausula(
                    cita, _antes_de_la_cita.get(cita_norm), _clausulas_de_la_base
                )
            if distinto:
                issues.append(
                    {
                        "tipo": "CITA_LITERAL_FALSA",
                        "severidad": "ALTA",
                        "cita": "«" + (cita[:140] + "..." if len(cita) > 140 else cita) + "»",
                        "detalle": distinto
                        + ". Así radicada, la entidad compara con el texto real y "
                        "desestima la defensa.",
                        "sugerencia": (
                            "Copie el texto tal como está, con sus cifras y sin saltarse "
                            "palabras que cambian el sentido, o quite las comillas."
                        ),
                        "forma": "final_que_no_esta_en_la_norma",
                    }
                )
            continue
        issues.append(
            {
                "tipo": "CITA_LITERAL_FALSA",
                "severidad": "ALTA",
                "cita": "«" + (cita[:140] + "..." if len(cita) > 140 else cita) + "»",
                "detalle": _donde_se_aparta(
                    fuera, corpus_normalizado, _fuentes, prefiere_contrato=_es_de_clausula
                )
                or (
                    "La cita no sigue igual que la norma o el contrato: "
                    + _desde_donde_no_esta(fuera, corpus_normalizado)
                    + ". Así radicada, la entidad compara con la norma y desestima la "
                    "defensa."
                ),
                "sugerencia": (
                    "Cite el texto tal como está en la norma o el contrato (puede "
                    "recortarlo con «…»), o quite las comillas si quería parafrasear."
                ),
                "forma": "final_que_no_esta_en_la_norma",
            }
        )
    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CITAS_5}


#: Lo que `_citas_literales_lo_que_se_busca` le devuelve a `verificar_citas`.
_SALIDAS_DE_CITAS_4 = (
    "_antes_de_la_cita",
    "_citas_de_clausula",
    "_clausulas_de_la_base",
    "_fuentes",
    "_textos_por_norma",
    "corpus_normalizado",
)


def _citas_literales_lo_que_se_busca(
    *,
    eps,
    texto,
    texto_glosa,
    _antes=_NO_EXISTE,
    c=_NO_EXISTE,
    normas=_NO_EXISTE,
) -> dict:
    """La revisión de las citas, 4 de 5: el corpus de normas y de cláusulas donde se busca
    cada cita literal, y lo que ya se leyó de las fuentes.

    Fase 2b de la auditoría (`docs/AUDITORIA_DEL_MOTOR_07122026.md`, sección 7: ninguna función
    de más de 300 renglones). Movido tal cual desde `verificar_citas` (dentro de su
    `if citas_literales:`), con sus comentarios y en el mismo orden.

    Devuelve, con los mismos nombres, lo que `verificar_citas` lee después.
    """
    # Lo que no existía en `verificar_citas` tampoco existe aquí.
    if _antes is _NO_EXISTE:
        del _antes
    if c is _NO_EXISTE:
        del c
    if normas is _NO_EXISTE:
        del normas
    # Construir corpus completo de TODOS los textos normativos para búsqueda
    corpus_normas = " ".join(
        _normalizar(n.get("texto", ""))
        + " "
        + _normalizar(n.get("ratio_literal", ""))
        + " "
        + _normalizar(n.get("extracto_judicial", ""))
        + " "
        + " ".join(_normalizar(a.get("texto", "")) for a in (n.get("articulos") or {}).values())
        for n in normas.values()
    )
    # Ampliar corpus con clausulas literales extraidas del PDF del contrato
    # firmado con la EPS. Una cita textual del contrato debe pasar como
    # VALIDA (no como CITA_LITERAL_FALSA) — el contrato es texto autoritativo
    # tan valido como una norma.
    corpus_clausulas = _corpus_clausulas_contrato(eps=eps)
    corpus_normalizado = corpus_normas + " " + corpus_clausulas
    # 29-09-2026 (GL-4675) — y el Anexo Técnico 1 de la Resolución 1885 de
    # 2024, transcrito del PDF oficial: su texto también es literal, y el
    # texto del 17-09 cita entre comillas el nombre de una de sus listas.
    # Cada renglón por separado, con un «|» en medio que ninguna cita
    # normalizada puede traer: así no se arma una cita con dos pedazos.
    try:
        from app.services.anexos_soportes import textos_literales_del_anexo

        corpus_normalizado += " | " + " | ".join(
            _normalizar(x) for x in textos_literales_del_anexo()
        )
    except Exception:  # noqa: BLE001 — sin el anexo se verifica como antes
        pass  # adorno: sin el anexo se verifica como antes: con el corpus del motor
    # 09-12-2026 (P-66, G-73): y el texto de la glosa, aparte con su «|».
    if texto_glosa:
        corpus_normalizado += " | " + _normalizar(texto_glosa)
    # Los textos originales, con su nombre: solo se arman si alguna cita no
    # está, para que el aviso diga dónde se aparta (`_donde_se_aparta`).
    _fuentes_armadas: list[list[tuple[str, str, str]]] = []
    # El texto de cada norma, normalizado, cuando una cita lo necesita (23-11).
    _textos_por_norma: dict[str, str] = {}

    def _fuentes() -> list[tuple[str, str, str]]:
        if not _fuentes_armadas:
            _fuentes_armadas.append(_fuentes_del_corpus(normas, eps))
        return _fuentes_armadas[0]

    # Las citas que la oración atribuye a una cláusula («LA CLÁUSULA QUINTA
    # ESTABLECE: «…»»): si su texto es también el de una ley, el aviso
    # nombra la cláusula.
    _antes_de_la_cita: dict[str, str] = {}
    for c, _antes in citas_de_clausula(texto):
        if len(_normalizar(c.contenido).split()) >= 2:
            _antes_de_la_cita.setdefault(_normalizar(c.contenido.strip()), _antes)
    _citas_de_clausula = set(_antes_de_la_cita)
    _clausulas_leidas: list[list[Clausula]] = []

    def _clausulas_de_la_base() -> list[Clausula]:
        if not _clausulas_leidas:
            _clausulas_leidas.append(textos_de_las_clausulas(eps) if eps else [])
        return _clausulas_leidas[0]

    _lo_que_queda = locals()
    return {n: _lo_que_queda.get(n, _NO_EXISTE) for n in _SALIDAS_DE_CITAS_4}


def verificar_citas(
    dictamen_html: str,
    eps: Optional[str] = None,
    evidencia: Optional[str] = None,
    documentos_recibidos: Optional[set[str]] = None,
    primer_dia_del_servicio=None,
    texto_glosa: Optional[str] = None,
) -> dict:
    """Escanea el dictamen y devuelve un reporte de validación.

    Estructura:
        {
          "total_citas": int,
          "ok": int,
          "issues": [
            {
              "tipo": "NORMA_INEXISTENTE" | "ARTICULO_FUERA_DE_NORMA"
                      | "CITA_LITERAL_FALSA" | "CITA_VACIA"
                      | "CUPS_INEXISTENTE" | "FOLIO_INVENTADO",
              "severidad": "ALTA" | "MEDIA" | "BAJA",
              "cita": str,      # lo que aparece en el dictamen
              "detalle": str,   # explicación
              "sugerencia": str | None,
            }
          ],
          "tiene_problemas_graves": bool,  # alguna severidad ALTA
        }

    `evidencia` es el texto que la IA tuvo a la vista para redactar (contexto
    de los PDF + texto de la glosa). Si no se pasa, los folios NO se revisan:
    sin saber qué leyó la IA no se puede decir que inventó nada.

    `primer_dia_del_servicio` es la fecha de la primera atención que consta
    (la primera del RIPS). Con ella, una norma derogada ANTES de ese día ya
    no regía para nada de lo atendido: el hallazgo es grave (05-10-2026,
    decisión de Yesid). No sirve una fecha de radicación: es posterior al
    servicio y no dice cuándo empezó.

    `documentos_recibidos` son las clases de soporte que de verdad le llegaron
    a la IA (`extractor_folios.documentos_a_la_vista` sobre el prompt enviado).
    Con ellas se avisa cuando el escrito afirma lo que dice un documento que
    no le llegó. Sin ellas (None) ese aviso no se da.

    `texto_glosa` (09-12-2026, P-66): el texto de la glosa. Lo que el escrito copia de
    ella entre comillas, tal cual, no es una cita falsa: es lo que el motor le entregó a
    la IA (MG-08). Yesid: «Que la glosa cuente como lo que el motor le entrega a la IA:
    citarla tal cual no es inventar». Sin él, como antes.

    Si el corpus no se puede importar, devuelve reporte vacío (no rompe nada).
    """
    issues: list[dict] = []
    total_citas = 0

    # 19-08-2026. Estos dos caminos devolvían lo MISMO que «revisé y está
    # limpio»: cero citas, cero problemas. Y con eso el dictamen se llevaba el
    # sello verde «✓ VALIDADO POR QUALITY GATE» sin que nadie lo hubiera
    # revisado — un sello de calidad sobre un documento que se radica ante la
    # EPS, puesto sin haber mirado nada.
    #
    # `verificado` distingue las dos cosas. La pantalla solo estampa el sello
    # cuando es True.
    try:
        from app.services.normativa_completa import _TODAS_LAS_NORMAS as normas  # noqa: F401 (pasa a un tramo con locals().get)
    except Exception as e:  # noqa: BLE001 - se avisa, no se finge
        logger.warning("[CITAS] no se pudo cargar el corpus de normas: %s", e)
        return {
            "total_citas": 0,
            "ok": 0,
            "issues": [],
            "tiene_problemas_graves": False,
            "verificado": False,
            "motivo_no_verificado": (
                "No se pudo cargar el corpus de normas del sistema, así que las "
                "citas de este dictamen NO se revisaron. Verifíquelas a mano "
                "antes de radicar."
            ),
        }

    if not dictamen_html:
        return {
            "total_citas": 0,
            "ok": 0,
            "issues": [],
            "tiene_problemas_graves": False,
            "verificado": False,
            "motivo_no_verificado": "El dictamen llegó vacío: no había qué revisar.",
        }

    # Fase 2b: movido tal cual a `_citas_las_normas_y_las_sentencias`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _citas_1 = _citas_las_normas_y_las_sentencias(
        dictamen_html=dictamen_html,
        issues=issues,
        primer_dia_del_servicio=primer_dia_del_servicio,
        total_citas=total_citas,
        normas=locals().get("normas", _NO_EXISTE),
    )
    texto = _citas_1["texto"]
    total_citas = _citas_1["total_citas"]
    if _citas_1["_leido"] is not _NO_EXISTE:
        _leido = _citas_1["_leido"]
    if _citas_1["clave"] is not _NO_EXISTE:
        clave = _citas_1["clave"]

    # Fase 2b: movido tal cual a `_citas_los_articulos`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _citas_2 = _citas_los_articulos(
        evidencia=evidencia,
        issues=issues,
        texto=texto,
        total_citas=total_citas,
        clave=locals().get("clave", _NO_EXISTE),
        normas=locals().get("normas", _NO_EXISTE),
    )
    total_citas = _citas_2["total_citas"]
    if _citas_2["clave"] is not _NO_EXISTE:
        clave = _citas_2["clave"]

    # Fase 2b: movido tal cual a `_citas_las_vacias_y_lo_leido`. Lo que algún camino no crea va y vuelve
    # como no existía (`_NO_EXISTE`).
    _citas_3 = _citas_las_vacias_y_lo_leido(
        evidencia=evidencia,
        issues=issues,
        texto=texto,
        total_citas=total_citas,
        _leido=locals().get("_leido", _NO_EXISTE),
        clave=locals().get("clave", _NO_EXISTE),
    )
    _leido = _citas_3["_leido"]
    citas_literales = _citas_3["citas_literales"]
    formas = _citas_3["formas"]
    total_citas = _citas_3["total_citas"]
    if _citas_3["_antes"] is not _NO_EXISTE:
        _antes = _citas_3["_antes"]
    if _citas_3["c"] is not _NO_EXISTE:
        c = _citas_3["c"]
    if citas_literales:
        # Fase 2b: movido tal cual a `_citas_literales_lo_que_se_busca`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _citas_4 = _citas_literales_lo_que_se_busca(
            eps=eps,
            texto=texto,
            texto_glosa=texto_glosa,
            _antes=locals().get("_antes", _NO_EXISTE),
            c=locals().get("c", _NO_EXISTE),
            normas=locals().get("normas", _NO_EXISTE),
        )
        _antes_de_la_cita = _citas_4["_antes_de_la_cita"]
        _citas_de_clausula = _citas_4["_citas_de_clausula"]
        _clausulas_de_la_base = _citas_4["_clausulas_de_la_base"]
        _fuentes = _citas_4["_fuentes"]
        _textos_por_norma = _citas_4["_textos_por_norma"]
        corpus_normalizado = _citas_4["corpus_normalizado"]

        # Fase 2b: movido tal cual a `_citas_las_literales_una_por_una`. Lo que algún camino no crea va y vuelve
        # como no existía (`_NO_EXISTE`).
        _citas_5 = _citas_las_literales_una_por_una(
            _antes_de_la_cita=_antes_de_la_cita,
            _citas_de_clausula=_citas_de_clausula,
            _clausulas_de_la_base=_clausulas_de_la_base,
            _fuentes=_fuentes,
            _leido=_leido,
            _textos_por_norma=_textos_por_norma,
            citas_literales=citas_literales,
            corpus_normalizado=corpus_normalizado,
            evidencia=evidencia,
            formas=formas,
            issues=issues,
            texto=texto,
            total_citas=total_citas,
            normas=locals().get("normas", _NO_EXISTE),
        )
        total_citas = _citas_5["total_citas"]

    # 6. Códigos CUPS que no existen en el catálogo oficial.
    _verificar_cups(texto, issues, evidencia)
    total_citas += len(PAT_CUPS.findall(texto))

    # 7. Folios que el dictamen afirma y que no están en el expediente leído.
    _verificar_folios(texto, issues, evidencia)
    _verificar_afirmaciones_documentales(texto, issues, evidencia)
    _verificar_documentos_no_recibidos(texto, issues, documentos_recibidos)
    if evidencia is not None:
        from app.services.extractor_folios import folios_citados as _fc

        total_citas += len(_fc(texto))

    # Las citas buenas se cuentan antes de juntar los avisos repetidos: cada
    # aparición de una cita con problema sigue sin contar como buena.
    ok = max(0, total_citas - len(issues))
    issues = _un_aviso_por_hallazgo(issues)
    tiene_graves = any(i["severidad"] == "ALTA" for i in issues)

    if issues:
        logger.info(
            f"[CITATION-VERIFIER] {len(issues)} issues "
            f"({sum(1 for i in issues if i['severidad'] == 'ALTA')} ALTA) en {total_citas} citas"
        )

    return {
        "total_citas": total_citas,
        "ok": ok,
        "issues": issues,
        "tiene_problemas_graves": tiene_graves,
        # Sí se revisó de verdad: la pantalla puede estampar el sello.
        "verificado": True,
        # 26-08-2026: el sello decía «N citas contra corpus · 0 hallazgos» sin
        # decir NUNCA qué tan de fiar es ese corpus. Esa semana se descubrió
        # que 21 de las 26 normas guardadas tenían algún artículo con el nombre
        # o el texto inventado — o sea que el sello estuvo meses certificando
        # contra una lista que nadie había contrastado.
        # Ahora el sello lleva su propia hoja de vida.
        "corpus": _estado_del_corpus(),
    }
