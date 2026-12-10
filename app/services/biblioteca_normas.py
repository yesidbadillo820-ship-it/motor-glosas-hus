"""La biblioteca de normas de la pantalla «Tarifas y normas».

11-11-2026 (P-119, prueba y error de «Consultar»). La pantalla buscaba en una
lista de 132 entradas que nadie había verificado contra la fuente oficial (lo
decía su propio aviso). En la prueba no contestó lo que se le preguntaba: a
«¿cuál es el plazo para responder una glosa?» devolvía la Ley 1438 en general
y siete tarjetas «Código de Glosa», y el artículo 57 —el que lo dice— no
salía. Además traía datos que el motor sabía que estaban mal: nueve normas no
vigentes figuraban como vigentes, y la Res. 2284 de 2023 con otro nombre.

Ahora busca en las MISMAS normas que usa el escrito de una glosa
(`normativa_completa`). Cada resultado trae:

- el texto del artículo, cuando el motor lo tiene cargado;
- para qué sirve ese artículo al contestar una glosa;
- si la norma sigue vigente y, si no, quién la derogó y desde cuándo;
- contra qué fuente se verificó, cuando consta.

No inventa: lo que el motor no tiene cargado no sale, y se dice.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Any, Optional

from app.services import normativa_completa as _nc

# Los grupos del corpus, con el nombre que ve el auditor.
_GRUPOS: tuple[tuple[str, str], ...] = (
    ("LEYES", "Leyes"),
    ("DECRETOS", "Decretos"),
    ("RESOLUCIONES", "Resoluciones y circulares de tarifas"),
    ("CIRCULARES", "Circulares y manuales"),
    ("CODIGOS", "Códigos"),
    ("JURISPRUDENCIA", "Sentencias"),
    ("ACUERDOS", "Acuerdos"),
)

# Palabras que no dicen nada de la norma que se busca.
_VACIAS = frozenset(
    """
    que cual cuales como para por los las del una uno unos unas con sin the and
    son ser hay esta este esto estan sobre cuando donde quien quienes dice dicen
    decir norma normas regula regulan aplica aplican tiene tienen debe deben
    puede pueden entre desde hasta tras ante bajo segun muy mas menos tambien
    pero porque pues sus les nos mis tus eso esa ese aqui alla asi todo toda
    todos todas otro otra otros otras cada algun alguna colombia colombiano
    """.split()
)

# Las que nombran un tipo de norma: están en media biblioteca y no ordenan nada.
_GENERICAS = frozenset(
    "ley leyes decreto decretos resolucion resoluciones res circular circulares acuerdo "
    "acuerdos sentencia sentencias articulo articulos art numero".split()
)

# Palabras que el auditor usa como si fueran la misma. La norma dice «veinte
# (20) días hábiles» y «dar respuesta»; él pregunta por «el plazo para
# responder». Sin esto, el artículo 57 de la Ley 1438 no contestaba su propia
# pregunta. Cada entrada es una palabra completa, escrita como expresión.
_FAMILIAS: tuple[tuple[str, ...], ...] = (
    ("plazos?", "terminos?", "dias?", "dia habil", "oportun[a-z]*"),
    ("respond[a-z]*", "respuestas?", "contest[a-z]*"),
    ("devoluci[a-z]*", "devolv[a-z]*", "devuelt[a-z]*"),
    ("objeci[a-z]*", "objeta[a-z]*"),
    ("pagos?", "pagar[a-z]*", "pagad[a-z]*", "pague[a-z]*"),
    ("mora", "morator[a-z]*"),
)

# Terminaciones que hacen de una palabra otra de la misma familia
# («radicación», «radicar», «radicado»). De la más larga a la más corta.
_TERMINACIONES = (
    "amientos",
    "imientos",
    "amiento",
    "imiento",
    "aciones",
    "iciones",
    "idades",
    "ciones",
    "siones",
    "acion",
    "icion",
    "mente",
    "arios",
    "arias",
    "idad",
    "cion",
    "sion",
    "ario",
    "aria",
    "ados",
    "adas",
    "idos",
    "idas",
    "ando",
    "iendo",
    "ado",
    "ada",
    "ido",
    "ida",
)

# Con qué palabra se nombra cada tipo de norma en la clave del corpus.
_TIPOS = {
    "ley": "LEY",
    "decreto": "DECRETO",
    "resolucion": "RESOLUCION",
    "res": "RESOLUCION",
    "circular": "CIRCULAR",
    "acuerdo": "ACUERDO",
    "sentencia": "SENTENCIA",
}

_RE_CLAVE = re.compile(
    r"^(LEY|DECRETO|RESOLUCION|CIRCULAR|ACUERDO|SENTENCIA)\s+(?:[A-Z]{1,2}-)?0*(\d+)\s+DE\s+(\d{4})"
)
_RE_REFERENCIA = re.compile(
    r"\b(ley|decreto|resolucion|res|circular|acuerdo|sentencia)\s+"
    r"(?:externa\s+|conjunta\s+|no\s+|numero\s+|n\s+)*(?:[a-z]{1,2}\s+)?0*(\d{1,7})"
    r"(?:\s+(?:de|del)\s+((?:19|20)\d{2}))?"
)
_RE_ARTICULO = re.compile(r"\b(?:articulo|art)\s+(\d+(?:\s\d+)*)\b")


def _norm(texto: Any) -> str:
    """Minúsculas, sin tildes y sin signos: para comparar, no para mostrar."""
    if not texto:
        return ""
    if isinstance(texto, (list, tuple)):
        texto = " ".join(str(x) for x in texto)
    s = unicodedata.normalize("NFD", str(texto))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s)).strip()


def _raiz(palabra: str) -> str:
    """Sin la «s» del plural: «glosas» y «glosa» cuentan como la misma palabra."""
    if len(palabra) > 3 and palabra.endswith("s") and not palabra.endswith("ss"):
        return palabra[:-1]
    return palabra


def _terminos(pregunta: str) -> list[str]:
    """Las palabras de la pregunta que sirven para buscar, sin repetir."""
    vistos: list[str] = []
    for palabra in _norm(pregunta).split():
        if palabra.isdigit():
            if len(palabra) >= 2 and palabra not in vistos:
                vistos.append(palabra)
            continue
        if len(palabra) < 3 or palabra in _VACIAS or palabra in _GENERICAS:
            continue
        raiz = _raiz(palabra)
        if raiz not in vistos and raiz not in _VACIAS and raiz not in _GENERICAS:
            vistos.append(raiz)
    return vistos


def _patron(termino: str) -> re.Pattern:
    """Cómo se busca una palabra de la pregunta dentro de un texto ya normalizado.

    Por palabra completa, nunca por pedazo: «plazo» no puede encontrar
    «reemplazo», ni «médica» encontrar «medicamento», ni «mora» encontrar
    «moral». Se aceptan el plural y las palabras de la misma familia
    («radicación» encuentra «radicar» y «radicado»; «plazo», «días hábiles»).
    """
    ini, fin = r"(?:^| )", r"(?= |$)"
    if termino.isdigit():
        return re.compile(rf"{ini}0*{int(termino)}{fin}")
    for familia in _FAMILIAS:
        if any(re.fullmatch(m, termino) for m in familia):
            return re.compile(rf"{ini}(?:{'|'.join(familia)}){fin}")
    for terminacion in _TERMINACIONES:
        raiz = termino[: -len(terminacion)]
        if termino.endswith(terminacion) and len(raiz) >= 4:
            return re.compile(rf"{ini}{re.escape(raiz)}[a-z]{{0,8}}{fin}")
    if len(termino) >= 6 and termino[-2:] in ("ar", "er", "ir"):
        return re.compile(rf"{ini}{re.escape(termino[:-2])}[a-z]{{0,7}}{fin}")
    if len(termino) >= 5 and termino[-1] in "aeo":
        return re.compile(rf"{ini}{re.escape(termino[:-1])}(?:[aeo]s?|es)?{fin}")
    return re.compile(rf"{ini}{re.escape(termino)}(?:es|s)?{fin}")


# Cuando dos normas contestan igual de bien, va primero la de más rango: el
# Decreto 4747 de 2007 da 30 días hábiles para formular la glosa y el Art. 57
# de la Ley 1438 de 2011, que es posterior y prevalece, los bajó a 20.
_RANGO = {
    "LEYES": 0,
    "CODIGOS": 1,
    "DECRETOS": 2,
    "RESOLUCIONES": 3,
    "CIRCULARES": 4,
    "ACUERDOS": 5,
    "JURISPRUDENCIA": 6,
}


def _rango(clave: str) -> int:
    for atributo, puesto in _RANGO.items():
        if clave in getattr(_nc, atributo, {}):
            return puesto
    return 9


def _grupo_de(clave: str) -> str:
    for atributo, nombre in _GRUPOS:
        if clave in getattr(_nc, atributo, {}):
            return nombre
    return ""


def _fecha(iso: str) -> str:
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(iso or ""))
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else str(iso or "")


def estado_de(norma: dict) -> dict[str, Any]:
    """Si la norma rige, en palabras: lo que se le muestra al auditor.

    `vigente` es True, False o None. None es «no aplica» (una sentencia, un
    artículo de un código) o «el motor no lo tiene confirmado».
    """
    if norma.get("vigencia_sin_confirmar"):
        return {
            "vigente": None,
            "estado": "Vigencia sin confirmar",
            "derogada": "El motor no tiene confirmado si esta norma sigue vigente: "
            "verifíquelo antes de citarla.",
        }
    if "vigente" not in norma:
        return {"vigente": None, "estado": "", "derogada": ""}
    # 01-12-2026 (Fase 0 del plan de normativa, MG-36): la suspendida y la
    # compilada en otra norma, leídas de la ficha con `estado_de_la_norma`.
    est = _nc.estado_de_la_norma(norma)
    if est["estado"] == "suspendida":
        hasta = f" hasta el {est['hasta'].strftime('%d-%m-%Y')}" if est["hasta"] else ""
        por = str(est["por"] or "").strip()
        return {
            "vigente": None,
            "estado": "Suspendida",
            "derogada": f"Suspendida{hasta}" + (f": la suspendió {por}" if por else "") + ".",
        }
    if est["estado"] == "compilada" and norma.get("vigente"):
        # «None» y no «True»: la pantalla la pinta en ámbar (es-revisar), no en verde.
        en = str(est["en"] or "").strip()
        return {
            "vigente": None,
            "estado": "Compilada en otra norma",
            "derogada": (f"Quedó compilada en {en}" if en else "Quedó compilada en otra norma")
            + ". Antes de citarla, vea con qué número rige hoy.",
        }
    if norma.get("vigente"):
        return {"vigente": True, "estado": "Vigente", "derogada": ""}
    partes = []
    por = str(norma.get("derogada_por") or "").strip()
    desde = _fecha(norma.get("derogada_desde") or "")
    if por:
        # «la derogó la Resolución 948…» ya es una frase; «el artículo 132 de…»
        # o «Resolución 2335 de 2023, artículo 20…» nombran a quien la derogó.
        arranque = _norm(por).split(" ", 1)[0] if _norm(por) else ""
        if arranque in ("la", "lo", "fijo", "figura", "fue"):
            partes.append(por[0].upper() + por[1:])
        else:
            partes.append("La derogó " + por[0].lower() + por[1:])
    if desde:
        partes.append(f"No rige desde el {desde}")
    if not partes:
        partes.append("El motor la tiene como no vigente; no tiene anotado quién la derogó")
    return {
        "vigente": False,
        "estado": "No vigente",
        "derogada": ". ".join(p.rstrip(". ") for p in partes) + ".",
    }


def _rotulo_articulo(numero: str) -> str:
    """«57» → «Art. 57»; «art_14» → «Art. 14»; «plazos» → «Plazos»."""
    limpio = str(numero or "").strip()
    m = re.match(r"^(?:art_)?(\d+(?:\.\d+)*)$", limpio)
    if m:
        return f"Art. {m.group(1)}"
    return limpio.replace("_", " ").capitalize()


def _es_sentencia(clave: str) -> bool:
    return clave in _nc.JURISPRUDENCIA


def _ambito(clave: str, norma: dict) -> str:
    """De qué trata la norma, según el motor. De una sentencia, nada.

    11-11-2026. Las sentencias se verificaron contra la relatoría de la Corte
    el 24-08-2026 y se les corrigió el título, la regla y a qué aplican, pero
    a varias les quedó el «ámbito» de antes: la T-385 de 2023 decía
    «Defensa de prestadores frente a EPS» y es un caso de nacionalidad de una
    niña. Aquí ese campo no se muestra ni se usa para buscar: de una
    sentencia valen el título, la regla y el «aplica a».

    09-12-2026 (P-189): el ámbito de esas once ya se corrigió en las normas del
    motor, con el título verificado. Aquí sigue igual: no se muestra.
    """
    return "" if _es_sentencia(clave) else str(norma.get("ambito") or "")


def _texto_de_la_norma(clave: str, norma: dict) -> str:
    """Lo que el motor tiene de la norma entera, cuando no hay artículo."""
    for campo in ("texto", "ratio_literal", "ratio"):
        valor = str(norma.get(campo) or "").strip()
        if valor:
            return valor
    return _ambito(clave, norma)


def _ficha(clave: str, norma: dict, articulo: Optional[str] = None) -> dict[str, Any]:
    """Un resultado, con todo lo que la pantalla muestra."""
    art = (norma.get("articulos") or {}).get(articulo) if articulo else None
    salida: dict[str, Any] = {
        "clave": clave,
        "norma": norma.get("nombre", clave),
        "grupo": _grupo_de(clave),
        "articulo": articulo if art else None,
        "articulo_rotulo": _rotulo_articulo(articulo) if art else "",
        "titulo": (art or norma).get("titulo", "") or "",
        "de_que_trata": _ambito(clave, norma),
        "texto": (art.get("texto", "") if art else _texto_de_la_norma(clave, norma)) or "",
        # El texto de un artículo es el de la norma; el de una norma sin
        # artículos cargados es el resumen que tiene el motor.
        "texto_es_literal": bool(art),
        "aplicacion": (
            (art.get("aplicacion", "") if art else "")
            or str(norma.get("aplicacion") or norma.get("aplica_a") or "")
        ),
        "notas": str(norma.get("notas") or ""),
        "verificada": str(norma.get("verificada") or ""),
        "num_articulos": len(norma.get("articulos") or {}),
        **estado_de(norma),
    }
    if _es_sentencia(clave):
        # De una sentencia no se dice «vigente»: se dice quién la profirió.
        if salida["vigente"]:
            salida["vigente"], salida["estado"] = None, ""
        ponente = str(norma.get("magistrado_ponente") or "").strip()
        salida["de_que_trata"] = " · ".join(
            x for x in (str(norma.get("corte") or ""), f"M.P. {ponente}" if ponente else "") if x
        )
    return salida


def _mejor_peso(patron: re.Pattern, campos: tuple[tuple[str, int], ...]) -> int:
    """El peso del campo más importante donde aparece la palabra (0 si en ninguno)."""
    mejor = 0
    for texto, peso in campos:
        if peso > mejor and patron.search(texto):
            mejor = peso
    return mejor


def _campos_de_la_norma(clave: str, norma: dict) -> tuple[tuple[str, int], ...]:
    return (
        (_norm(norma.get("keywords")), 4),
        (_norm(norma.get("nombre")), 4),
        (_norm(norma.get("titulo")), 4),
        (_norm(_ambito(clave, norma)), 2),
        (
            _norm(
                " ".join(
                    str(norma.get(c) or "")
                    for c in ("texto", "ratio", "ratio_literal", "notas", "aplicacion", "aplica_a")
                )
            ),
            1,
        ),
    )


def _campos_del_articulo(art: dict) -> tuple[tuple[str, int], ...]:
    return (
        (_norm(art.get("keywords")), 4),
        (_norm(art.get("titulo")), 4),
        (_norm(art.get("aplicacion")), 2),
        (_norm(art.get("texto")), 1),
    )


@lru_cache(maxsize=1)
def _indice() -> tuple:
    """Los textos de cada norma y de cada artículo, ya listos para comparar.

    Se arma una sola vez: las normas no cambian mientras el motor corre, y
    normalizar 151 normas y 51 artículos en cada búsqueda era trabajo repetido.
    """
    filas = []
    for clave, norma in _nc._TODAS_LAS_NORMAS.items():
        articulos = tuple(
            (num, _campos_del_articulo(art)) for num, art in (norma.get("articulos") or {}).items()
        )
        filas.append((clave, _campos_de_la_norma(clave, norma), articulos))
    return tuple(filas)


def _referencia(pregunta: str) -> tuple[list[str], Optional[str], str]:
    """Las normas que la pregunta nombra («ley 1438», «resolución 2284 de 2023»).

    Devuelve (claves del corpus, artículo que se pide, cómo se nombró). Si se
    nombra una norma que el motor no tiene, la lista viene vacía y el tercer
    dato dice cuál, para avisarlo.
    """
    q = _norm(pregunta)
    a = _RE_ARTICULO.search(q)
    articulo = a.group(1).replace(" ", ".") if a else None
    m = _RE_REFERENCIA.search(q)
    if not m:
        # «la 2284», «el 4747»: un número de cuatro cifras o más que es el de
        # una norma del motor. Con menos cifras no («100 días» no es la Ley 100).
        for suelto in re.findall(r"(?:^| )(\d{4,7})(?= |$)", q):
            claves = [
                clave
                for clave in _nc._TODAS_LAS_NORMAS
                if (c := _RE_CLAVE.match(clave)) and int(c.group(2)) == int(suelto)
            ]
            if claves:
                return claves, articulo, suelto
        return [], None, ""
    tipo = _TIPOS[m.group(1)]
    numero = int(m.group(2))
    anio = m.group(3)
    claves = []
    for clave in _nc._TODAS_LAS_NORMAS:
        c = _RE_CLAVE.match(clave)
        if not c or c.group(1) != tipo or int(c.group(2)) != numero:
            continue
        if anio and c.group(3) != anio:
            continue
        claves.append(clave)
    nombrada = f"{m.group(1)} {m.group(2)}" + (f" de {anio}" if anio else "")
    return claves, articulo, nombrada


def _articulo_cargado(norma: dict, pedido: str) -> Optional[str]:
    """La llave con la que el corpus guarda ese artículo («57», «art_14»)."""
    articulos = norma.get("articulos") or {}
    for llave in (pedido, f"art_{pedido}"):
        if llave in articulos:
            return llave
    return None


def _titulo_oficial(norma: dict, pedido: str) -> str:
    """El título oficial del artículo, si el motor lo tiene aunque no tenga el texto."""
    return str((norma.get("titulos_articulos") or {}).get(pedido) or "")


def _de_la_norma_nombrada(
    claves: list[str], articulo: Optional[str], terminos: list[str], limite: int
) -> tuple[list[dict], str]:
    """Cuando la pregunta nombra la norma: esa norma, y de ella lo que se pidió."""
    resultados: list[dict] = []
    nota = ""
    for clave in claves:
        norma = _nc._TODAS_LAS_NORMAS[clave]
        llave = _articulo_cargado(norma, articulo) if articulo else None
        if llave:
            resultados.append({**_ficha(clave, norma, llave), "score": 100})
        elif articulo:
            titulo = _titulo_oficial(norma, articulo)
            nota = (
                f"El motor no tiene cargado el texto del artículo {articulo} de "
                f"{norma.get('nombre', clave)}."
                + (f" Su título oficial es «{titulo}»." if titulo else "")
                + " Va la norma y los artículos que sí tiene."
            )
        resultados.append({**_ficha(clave, norma), "score": 90})
        patrones = [_patron(t) for t in terminos]
        otros = []
        for num, art in (norma.get("articulos") or {}).items():
            if num == llave:
                continue
            campos = _campos_del_articulo(art)
            puntos = sum(_mejor_peso(p, campos) for p in patrones)
            otros.append((puntos, num))
        otros.sort(key=lambda x: -x[0])
        for puntos, num in otros:
            resultados.append({**_ficha(clave, norma, num), "score": 50 + puntos})
    return resultados[:limite], nota


def buscar(pregunta: str, limite: int = 8) -> dict[str, Any]:
    """Lo que el motor tiene para contestar esa pregunta.

    Devuelve `resultados` (del más pertinente al menos) y `nota`, que dice lo
    que no se encontró cuando la pregunta nombró una norma o un artículo que
    el motor no tiene.
    """
    limite = max(1, min(int(limite or 8), 25))
    pregunta = (pregunta or "").strip()
    if not pregunta:
        return {"resultados": [], "nota": ""}

    claves, articulo, nombrada = _referencia(pregunta)
    terminos = _terminos(pregunta)
    # Los números con que se nombró la norma («1438», «2011») no son tema.
    sobran = set(_norm(nombrada).split()) | (set(articulo.split(".")) if articulo else set())
    if nombrada:
        terminos = [t for t in terminos if t not in sobran]
    if claves:
        resultados, nota = _de_la_norma_nombrada(claves, articulo, terminos, limite)
        return {"resultados": resultados, "nota": nota}

    nota = ""
    if nombrada:
        nota = (
            f"El motor no tiene «{nombrada}» entre sus normas verificadas. "
            "Va lo que sí tiene sobre lo demás de la pregunta."
        )
    if not terminos:
        return {"resultados": [], "nota": nota}

    patrones = [_patron(t) for t in terminos]
    # Cada candidato: (orden, clave, artículo o None, puntos, aciertos).
    candidatos: list[tuple[tuple, str, Optional[str], int, int]] = []
    for clave, campos_norma, articulos in _indice():
        norma = _nc._TODAS_LAS_NORMAS[clave]
        pesos_norma = [_mejor_peso(p, campos_norma) for p in patrones]
        no_vigente = norma.get("vigente") is False
        aciertos = sum(1 for p in pesos_norma if p)
        if aciertos:
            fuertes = sum(1 for p in pesos_norma if p >= 2)
            puntos = sum(pesos_norma)
            candidatos.append(
                (
                    (-fuertes, -aciertos, 1, no_vigente, _rango(clave), -puntos, clave),
                    clave,
                    None,
                    puntos,
                    aciertos,
                )
            )
        for num, campos in articulos:
            propios = [_mejor_peso(p, campos) for p in patrones]
            if not any(propios):
                continue
            # Lo que el artículo no dice pero su norma sí (el nombre, el tema)
            # cuenta poco: sirve para desempatar, no para colar todos los
            # artículos de una ley porque su título coincide.
            mezcla = [a or (1 if b else 0) for a, b in zip(propios, pesos_norma)]
            aciertos_art = sum(1 for p in mezcla if p)
            fuertes_art = sum(1 for p in propios if p >= 2)
            puntos_art = sum(mezcla)
            candidatos.append(
                (
                    (
                        -fuertes_art,
                        -aciertos_art,
                        0,
                        no_vigente,
                        _rango(clave),
                        -puntos_art,
                        f"{clave} {num}",
                    ),
                    clave,
                    num,
                    puntos_art,
                    aciertos_art,
                )
            )

    # Con una pregunta de tres palabras o más, lo que solo acierta una es
    # ruido («glosa» está en media biblioteca). Si nada acierta dos, va lo que haya.
    minimo = 2 if len(terminos) >= 3 else 1
    buenos = [c for c in candidatos if c[4] >= minimo] or candidatos
    buenos.sort(key=lambda c: c[0])
    resultados = [
        {**_ficha(clave, _nc._TODAS_LAS_NORMAS[clave], num), "score": puntos}
        for _orden, clave, num, puntos, _aciertos in buenos[:limite]
    ]
    return {"resultados": resultados, "nota": nota}


def listar() -> list[dict[str, Any]]:
    """Todas las normas que tiene el motor, por grupo y por nombre."""
    salida = []
    for clave, norma in _nc._TODAS_LAS_NORMAS.items():
        ficha = _ficha(clave, norma)
        salida.append(
            {
                "clave": clave,
                "nombre": ficha["norma"],
                "titulo": ficha["titulo"],
                "grupo": ficha["grupo"],
                "vigente": ficha["vigente"],
                "estado": ficha["estado"],
                "derogada": ficha["derogada"],
                "num_articulos": ficha["num_articulos"],
            }
        )
    salida.sort(key=lambda n: n["nombre"])
    return salida


def resumen() -> dict[str, int]:
    """Cuántas normas y cuántos artículos con texto tiene el motor."""
    normas = _nc._TODAS_LAS_NORMAS
    return {
        "normas": len(normas),
        "articulos": sum(len(n.get("articulos") or {}) for n in normas.values()),
        "no_vigentes": sum(1 for n in normas.values() if n.get("vigente") is False),
    }


def para_exportar() -> list[dict[str, Any]]:
    """El contenido completo, para el archivo que se descarga."""
    salida = []
    for clave, norma in sorted(_nc._TODAS_LAS_NORMAS.items()):
        ficha = _ficha(clave, norma)
        salida.append(
            {
                "clave": clave,
                "nombre": ficha["norma"],
                "titulo": ficha["titulo"],
                "grupo": ficha["grupo"],
                "de_que_trata": ficha["de_que_trata"],
                "vigente": ficha["vigente"],
                "estado": ficha["estado"],
                "derogada": ficha["derogada"],
                "notas": ficha["notas"],
                "verificada": ficha["verificada"],
                "keywords": list(norma.get("keywords") or []),
                "articulos": [
                    {
                        "articulo": num,
                        "titulo": art.get("titulo", ""),
                        "texto": art.get("texto", ""),
                        "aplicacion": art.get("aplicacion", ""),
                    }
                    for num, art in (norma.get("articulos") or {}).items()
                ],
            }
        )
    return salida
