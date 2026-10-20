"""Cuántas dosis dice el escrito de la IA que están probadas (partición por dosis).

01-09-2026 (prueba 4, SO0102). La glosa dice «FACTURADO POR 18 DOSIS»; la IA
leyó el kardex y escribió «QUINCE (15) DOSIS ADMINISTRADAS Y REGISTRADAS», y aun
así pidió el 100 %. El motor hace la cuenta (`glosa_service._particion_por_dosis`):
defiende las 15 y acepta las 3 sin registro, con RE9801.

La cifra se lee de la prosa: la IA no entrega un campo aparte con el total de
dosis del kardex. Leer prosa tiene dos riesgos, y las revisiones en contra de
octubre encontraron los dos:

- Décima (20-10): una defensa total que cuenta el kardex por partes («3 DOSIS
  ADMINISTRADAS POR DÍA DURANTE 6 DÍAS», «2 DOSIS EN URGENCIAS Y 16 EN
  HOSPITALIZACIÓN») se partía con el pedazo: «SE DEMUESTRAN 3 DOSIS … ACEPTA
  PARCIALMENTE».
- Undécima (20-10): el arreglo de la décima fue una lista de frases. Las
  redacciones vecinas se colaban («DIECISÉIS (16) EN HOSPITALIZACIÓN», «LAS 16
  RESTANTES», «EN CADA UNO DE LOS SEIS (6) DÍAS», «C/12 H»), y varias parciales
  verdaderas dejaron de partir y salían LISTO con RE9901, sin ningún aviso
  («QUINCE (15) DOSIS DE MEROPENEM 1 G IV CADA 8 HORAS ADMINISTRADAS», «… NO SE
  EVIDENCIAN 3 DOSIS ADMINISTRADAS»).

Por eso la lectura ya no responde sí o no, sino una de tres:

- ``parte``: una sola cifra de dosis probadas, dicha como total, sin nada en su
  oración que la vuelva un pedazo; si el escrito nombra las que faltan, cuadran.
- ``nada``: no hay cifra menor que las facturadas, o las cifras del propio
  escrito dan exactamente las facturadas (2 + 16; 3 al día × 6 días; un total de
  18), o la cifra es una frecuencia («1 DOSIS CADA 24 HORAS») y no una cuenta.
- ``duda``: todo lo demás. El motor no reparte plata ni pone RE9801: el escrito
  queda NO LISTO con un aviso que dice qué cifra nombra frente a las facturadas
  (`glosa_service.motivo_dosis_en_duda`).

Lo que se mira son números y palabras de una clase cerrada (unidades, la
negación, la frecuencia), no frases enteras. La solución de fondo sigue siendo
un dato: que la IA entregue el total de dosis del kardex en un campo propio. Eso
lo decide Yesid.
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass
from typing import Optional

_I = re.IGNORECASE

# «N DOSIS [DE …] ADMINISTRADAS/APLICADAS/REGISTRADAS…»: la cifra de dosis
# probadas, como la escribe la IA. Es la expresión del 01-09.
RE_DOSIS_SOPORTADAS = re.compile(
    r"(?:\((\d{1,4})\)|\b(\d{1,4}))\s+DOSIS\s+(?:DE\s+[^,.;]{0,40}\s+)?"
    r"(?:ADMINISTRAD|APLICAD|REGISTRAD|SOPORTAD|EVIDENCIAD)",
    _I,
)

# Una cifra suelta: «16», «(16)». No un pedazo de otro número (1.980.000, 02/08,
# 08:00, CURB-65, SO0102, 8H).
_RE_CIFRA = re.compile(r"(?<![\w$./,:\-])(?:\((\d{1,4})\)|(\d{1,4}))(?![\w%/\-]|[.,:]\d)")

# Lo que no es una cuenta de dosis, por la palabra que sigue: la dosis del
# medicamento (1 G, 40 MG), una duración que no son días, puntajes, folios, una
# fecha («7 DE AGOSTO», «DE 2026»).
_MESES = (
    r"ENERO|FEBRERO|MARZO|ABRIL|MAYO|JUNIO|JULIO|AGOSTO|SEPTIEMBRE|SETIEMBRE"
    r"|OCTUBRE|NOVIEMBRE|DICIEMBRE"
)
_RE_UNIDAD = re.compile(
    r"\s*(?:MG|MCG|G|GR|GRS|GRAMOS?|KG|ML|CC|L|UI|U|UNIDADES|MEQ|MMOL|%|H|HR|HRS|HORAS?"
    r"|MIN|MINUTOS?|SEMANAS?|MES|MESES|AÑOS?|PUNTOS?|FOLIOS?|P[AÁ]GINAS?|VECES|AM|PM"
    r"|DE\s+(?:" + _MESES + r")|DE\s+\d{4})(?![A-ZÁÉÍÓÚÑ])",
    _I,
)
# Los días: no son dosis, pero sirven para la cuenta «3 al día × 6 días».
_RE_DIAS = re.compile(r"\s*D[IÍ]AS?(?![A-ZÁÉÍÓÚÑ])", _I)
# Lo que no es una cuenta de dosis, por la palabra de antes: una norma, un
# artículo, un folio, una cama, el día de una fecha («ENTRE EL 2 Y EL 7»).
_RE_REFERENCIA_ANTES = re.compile(
    r"(?:\b(?:ART[IÍ]CULOS?|ARTS?|LEY(?:ES)?|DECRETOS?|RESOLUCI[OÓ]N(?:ES)?|RES|CIRCULAR(?:ES)?"
    r"|NUMERAL(?:ES)?|LITERAL(?:ES)?|INCISOS?|PAR[AÁ]GRAFOS?|FOLIOS?|P[AÁ]GINAS?|PUNTOS?"
    r"|CAMAS?|PISOS?|HABITACI[OÓ]N|C[OÓ]DIGOS?|CUPS|NRO|N[UÚ]MERO|ANEXOS?|CL[AÁ]USULAS?"
    r"|CONTRATOS?|VERSI[OÓ]N|ESCALA|EL|DEL|AL|ENTRE)\.?|\bNO\.|N[°º]|#)\s*$",
    _I,
)
# «DIECISÉIS (16)»: la palabra del número va antes del paréntesis.
_RE_NUMERO_EN_LETRAS_AL_FINAL = re.compile(
    r"\b(?:UN[OA]?|DOS|TRES|CUATRO|CINCO|SEIS|SIETE|OCHO|NUEVE|DIEZ|ONCE|DOCE|TRECE"
    r"|CATORCE|QUINCE|DIECI\w+|VEINTI?\w*|TREINTA|CUARENTA|CINCUENTA)\s*$",
    _I,
)

# Lo que sigue a una cifra suelta que cuenta dosis sin repetir la palabra: «Y 16
# EN HOSPITALIZACIÓN», «LAS 16 RESTANTES», «MIENTRAS QUE 16 FUERON», «Y 16.».
# Si sigue otro sustantivo («3 AUXILIARES», «3 SERVICIOS», «3 PENDIENTES»), no se
# sabe qué cuenta: no suma, pero tampoco deja partir.
_RE_SIGUE_ELIPTICA = re.compile(
    r"\s*(?:$|[,.;:)\]»”\"]|(?:DOSIS|APLICACIONES|ADMINISTRACIONES|AMPOLLAS|VIALES"
    r"|RESTANTES?|M[AÁ]S|OTRAS?|EN|DURANTE|DEL?|AL|A|CON|SIN|NO|SE|FUERON|FUE|EST[AÁ]N"
    r"|ESTABAN|QUEDARON|Y|E|O|NI|ENTRE|PARA|QUE)\b)",
    _I,
)

# Dónde termina una oración (el desglose se busca dentro de ella).
_RE_FIN_DE_ORACION = re.compile(r"(?<!\d)[.;:](?!\d)|\n")
# Dónde termina una cláusula, mirando hacia atrás desde la cifra y hacia
# adelante. «QUE» corta solo hacia atrás: «ES FALSO QUE NO EXISTA REGISTRO DE
# LAS 18» sigue negada, y «3 EN LAS QUE NO HAY REGISTRO» también.
_LIMITES = r"[,;:.()«»\"“”\n]|\b(?:Y|E|PERO|SINO|AUNQUE|MIENTRAS|PORQUE|PUES)\b"
_RE_LIMITE_ADELANTE = re.compile(_LIMITES, _I)
_RE_LIMITE_ATRAS = re.compile(_LIMITES + r"|\bQUE\b", _I)

# La negación es una clase cerrada de palabras.
_RE_NEGACION = re.compile(
    r"\b(?:NO|SIN|NI|NUNCA|FALTA|FALTAN|FALTANTES?|NINGUN[AO]?|AUSENCIA)\b", _I
)
# El verbo que prueba la administración.
_RE_VERBO_DE_PRUEBA = re.compile(
    r"\b(?:ADMINISTR|APLIC|REGISTR|SUMINISTR|EVIDENCI|CONST|SOPORT|ACREDIT|DOCUMENT)\w*", _I
)
# Lo que afirma un total («PARA UN TOTAL DE 18», «EN TOTAL CONSTAN LAS 18», «QUE
# SUMAN LAS 18», «LO QUE CORRESPONDE A LAS 18», «LAS 18 … SE ENCUENTRAN
# REGISTRADAS»).
_RE_AFIRMA_TOTAL = re.compile(
    r"\b(?:ADMINISTRAD|APLICAD|REGISTRAD|SOPORTAD|EVIDENCI|CONSTA|ACREDITA|DOCUMENTA"
    r"|ENCUENTRAN|TOTAL|SUMA|CORRESPONDE)\w*",
    _I,
)
# «15 DE LAS 18», «FRENTE A LAS 18», «DE UN TOTAL DE 18»: las facturadas como
# referencia, no como dosis probadas. «UN TOTAL DE 18» no es partitivo.
_RE_PARTITIVO = re.compile(
    r"(?:\bDE\s+(?:LAS|LOS)|\bFRENTE\s+A(?:\s+(?:LAS|LOS))?|\bSOBRE(?:\s+(?:LAS|LOS))?"
    r"|\bDE\s+UN\s+TOTAL\s+DE|(?<!TOTAL)(?<!\s)\s+DE)\s*$",
    _I,
)
# «Y EL RESTO EN HOSPITALIZACIÓN», «LAS 16 RESTANTES SE DILIGENCIARON EN PISO»,
# «LAS OTRAS 16 QUEDARON EN LA HOJA DE PISO», «LAS DEMÁS SE APLICARON EN PISO»:
# el escrito habla del resto de las dosis, en la misma oración o en otra. Si no
# lo niega («LAS 3 RESTANTES NO FUERON APLICADAS»), la cifra nombrada puede ser
# un pedazo: no se parte.
_RE_RESTO = re.compile(
    r"\bLAS\s+(?:\(?\d{1,3}\)?\s+)?(?:DOSIS\s+)?RESTANTES\b"
    r"|\b(?:LAS\s+)?OTRAS\s+\(?\d"
    r"|\bLAS\s+(?:OTRAS|DEM[AÁ]S)\b(?=\s+(?:DOSIS|SE|EN|FUERON|QUEDARON)\b)"
    r"|\bEL\s+RESTO\b(?:\s+DE\s+LAS\s+DOSIS)?(?=\s*(?:[,.;]|$|EN\b|SE\b|FUE|DURANTE))",
    _I,
)
# «EL PRIMER DÍA … 3 DOSIS, IGUAL QUE LOS CINCO DÍAS SIGUIENTES»: el pedazo de
# una serie, en la misma oración.
_RE_SERIE = re.compile(r"\bSIGUIENTES\b", _I)

# La frecuencia pegada al verbo de la cifra («… ADMINISTRADAS POR DÍA»). Solo
# justo después del verbo: «LA ORDEN MÉDICA DE MEROPENEM CADA 8 HORAS», delante
# de la cifra, es la descripción de la orden, no la posología de la cifra.
_RE_POSOLOGIA_TRAS_EL_VERBO = re.compile(
    r"\w*(?:\s+Y\s+(?:ADMINISTRAD|APLICAD|REGISTRAD|SOPORTAD|EVIDENCIAD)\w*)?"
    r"(?:\s*/\s*(?P<barra>D[IÍ]A|TURNO|NOCHE)(?![A-ZÁÉÍÓÚÑ])"
    r"|\s+(?:(?:EN|A|DURANTE|CON(?:\s+UN)?\s+INTERVALO\s+DE)\s+)?"
    r"(?:(?P<dia>POR\s+(?:CADA\s+)?(?:D[IÍ]A|TURNO|JORNADA|NOCHE)|AL\s+D[IÍ]A"
    r"|(?<=EN\s)EL\s+D[IÍ]A(?!\s+(?:\(?\d|DE\b|DEL\b))"
    r"|DIARI[OA]S?|DIARIAMENTE|(?:[A-ZÁÉÍÓÚÑ]+|\(?\d{1,2}\)?)\s+VECES\s+(?:AL|POR)\s+D[IÍ]A"
    r"|CADA\s+(?:UNO\s+DE\s+LOS|UNA\s+DE\s+LAS|D[IÍ]A|TURNO|JORNADA|NOCHE)(?![A-ZÁÉÍÓÚÑ]))"
    r"|(?P<intervalo>CADA\b|C\s*/|Q\s*\d|\(?\d{1,2}\)?\s*H(?:RS?|ORAS?)?(?![A-ZÁÉÍÓÚÑ]))))",
    _I,
)
# La frecuencia por día metida entre la cifra y el verbo: «3 DOSIS DE MEROPENEM
# AL DÍA ADMINISTRADAS». «CADA 8 HORAS» ahí es la orden, no la cuenta.
_RE_POR_DIA_EN_LA_CIFRA = re.compile(
    r"\b(?:AL|POR|CADA)\s+D[IÍ]A\b|\bDIARI|\bVECES\s+AL\s+D[IÍ]A|/\s*D[IÍ]A\b", _I
)
# Las horas del intervalo («CADA 8 HORAS», «C/12 H», «Q8H», «EN 24 HORAS»).
_RE_HORAS = re.compile(r"\(?(\d{1,2})\)?\s*H(?:RS?|ORAS?)?(?![A-ZÁÉÍÓÚÑ])", _I)


@dataclass
class _Cifra:
    n: int
    ini: int
    fin: int
    oracion: int
    con_verbo: bool  # «N DOSIS … ADMINISTRADAS»
    negada: bool
    texto_verbo: str = ""
    fin_verbo: int = 0
    estado: Optional[str] = None  # para las elípticas: «prueba», «lugar» o None


@dataclass
class LecturaDeDosis:
    """El resultado de leer el escrito: ``parte``, ``nada`` o ``duda``.

    ``cifra`` es la de las dosis probadas (``parte``) o la que se nombra en el
    aviso (``duda``); ``sin_registro`` dice si esa cifra es de las que faltan.
    """

    salida: str
    cifra: Optional[int] = None
    sin_registro: bool = False


def _clausula_atras(texto: str, ini: int, palabras: int = 7) -> str:
    trozo = texto[max(0, ini - 120) : ini]
    trozo = _RE_LIMITE_ATRAS.split(trozo)[-1]
    return " ".join(trozo.split()[-palabras:])


def _clausula_adelante(texto: str, fin: int) -> str:
    trozo = texto[fin : fin + 90]
    return _RE_LIMITE_ADELANTE.split(trozo)[0]


def _negada(texto: str, ini: int, fin: int) -> bool:
    return bool(
        _RE_NEGACION.search(_clausula_atras(texto, ini))
        or _RE_NEGACION.search(_clausula_adelante(texto, fin))
    )


def _antes_sin_la_palabra_del_numero(texto: str, ini: int, entre_parentesis: bool) -> str:
    antes = texto[max(0, ini - 60) : ini]
    if entre_parentesis:
        antes = _RE_NUMERO_EN_LETRAS_AL_FINAL.sub("", antes.rstrip())
    return antes


def _estado_de_la_eliptica(texto: str, ini: int, fin: int, desde: int) -> Optional[str]:
    """«Y 16 EN HOSPITALIZACIÓN» (lugar), «MIENTRAS QUE 16 FUERON ADMINISTRADAS»
    (prueba) o None: «LAS 3 RESTANTES FUERON SUSPENDIDAS» no dice si se
    aplicaron, y en «15 DOSIS ADMINISTRADAS POR 3 AUXILIARES» el 3 no cuenta
    dosis. Lo de atrás se mira desde `desde`: el verbo de la cifra anterior
    («15 DOSIS ADMINISTRADAS») no es de esta."""
    if not _RE_SIGUE_ELIPTICA.match(texto, fin):
        return None
    despues = _clausula_adelante(texto, fin)
    antes = _clausula_atras(texto[max(0, desde) :], ini - max(0, desde))
    if _RE_VERBO_DE_PRUEBA.search(despues) or _RE_VERBO_DE_PRUEBA.search(antes):
        return "prueba"
    sigue = re.sub(r"^\s*(?:(?:DOSIS|RESTANTES?|M[AÁ]S)\s+)*", "", despues, flags=_I)
    if re.match(r"(?:EN|DURANTE)\b", sigue, _I) or re.search(r"\bEN\b", antes, _I):
        return "lugar"
    return None


def _posologia(texto: str, c: _Cifra) -> tuple[Optional[str], Optional[int]]:
    """(«dia» | «intervalo» | None, horas del intervalo)."""
    if _RE_POR_DIA_EN_LA_CIFRA.search(c.texto_verbo):
        return "dia", None
    m = _RE_POSOLOGIA_TRAS_EL_VERBO.match(texto, c.fin_verbo)
    if not m:
        return None, None
    if m.group("barra") or m.group("dia"):
        return "dia", None
    if m.group("intervalo") is not None:
        h = _RE_HORAS.search(texto, m.start("intervalo"), m.start("intervalo") + 30)
        return "intervalo", (int(h.group(1)) if h else None)
    return None, None


def leer_dosis(argumento: str, facturadas: int) -> LecturaDeDosis:
    """Lee el escrito de la IA frente a las dosis facturadas. Ver el módulo."""
    texto = argumento or ""
    m_total = facturadas
    if not texto.strip() or m_total <= 0:
        return LecturaDeDosis("nada")

    cortes = [m.start() for m in _RE_FIN_DE_ORACION.finditer(texto)]

    def oracion(pos: int) -> int:
        return bisect.bisect_right(cortes, pos)

    cifras: list[_Cifra] = []
    dias: list[tuple[int, int]] = []  # (oración, días)
    grandes: list[tuple[_Cifra, bool]] = []  # (cifra ≥ facturadas, afirma un total)
    hasta_la_anterior = 0  # dónde terminó la cifra anterior (con su verbo)
    for m in _RE_CIFRA.finditer(texto):
        n = int(m.group(1) or m.group(2))
        despues = texto[m.end() :]
        if _RE_UNIDAD.match(despues):
            continue
        en_parentesis = m.group(1) is not None
        antes = _antes_sin_la_palabra_del_numero(texto, m.start(), en_parentesis)
        if _RE_REFERENCIA_ANTES.search(antes):
            continue
        if _RE_DIAS.match(despues):
            dias.append((oracion(m.start()), n))
            continue
        vm = RE_DOSIS_SOPORTADAS.match(texto, m.start())
        if n >= 1000 and not re.match(r"\s*DOSIS\b", despues, _I):
            continue  # un año o el número de una norma
        c = _Cifra(
            n=n,
            ini=m.start(),
            fin=m.end(),
            oracion=oracion(m.start()),
            con_verbo=vm is not None,
            negada=_negada(texto, m.start(), m.end()),
            texto_verbo=vm.group(0) if vm else "",
            fin_verbo=vm.end() if vm else 0,
        )
        desde, hasta_la_anterior = hasta_la_anterior, max(c.fin, c.fin_verbo)
        if n >= m_total:
            if c.negada or _RE_PARTITIVO.search(antes):
                continue  # la cita de la glosa, o las facturadas como referencia
            afirma = c.con_verbo or bool(
                _RE_AFIRMA_TOTAL.search(_clausula_atras(texto, c.ini))
                or _RE_AFIRMA_TOTAL.search(_clausula_adelante(texto, c.fin))
            )
            grandes.append((c, afirma))
            continue
        if not c.con_verbo and not c.negada:
            c.estado = _estado_de_la_eliptica(texto, c.ini, c.fin, desde)
        cifras.append(c)

    faltan = [c.n for c in cifras if c.negada]
    candidatas = [c for c in cifras if c.con_verbo and not c.negada]
    elipticas = [c for c in cifras if not c.con_verbo and not c.negada]
    afirma_total = any(a for _, a in grandes)
    hay_resto = any(not _negada(texto, r.start(), r.end()) for r in _RE_RESTO.finditer(texto))

    if not candidatas:
        if faltan:
            return LecturaDeDosis("duda", faltan[0], sin_registro=True)
        return LecturaDeDosis("nada")

    totales: list[int] = []  # cifras dichas como total, limpias
    partes: list[tuple[_Cifra, int]] = []  # pedazos que no cuadran, con su suma
    for c in candidatas:
        dias_aca = [d for o, d in dias if o == c.oracion]
        kind, horas = _posologia(texto, c)
        if kind is not None:
            prods = {c.n * d for d in dias_aca}
            if horas and 24 % horas == 0:
                prods |= {c.n * (24 // horas) * d for d in dias_aca}
            if kind == "dia" or c.n == 1:
                # Una frecuencia: «3 POR DÍA», «1 CADA 24 HORAS». Sin días no
                # cuenta dosis; con días, la cuenta tiene que llegar.
                if not dias_aca:
                    continue
                if max(prods) >= m_total:
                    afirma_total = True
                    continue
                partes.append((c, max(prods)))
                continue
            # «15 DOSIS ADMINISTRADAS CADA 8 HORAS»: ¿la cuenta o el intervalo?
            if m_total in prods:
                afirma_total = True
                continue
            partes.append((c, c.n))
            continue

        otras = [e.n for e in elipticas if e.oracion == c.oracion and e.estado] + [
            o.n for o in candidatas if o is not c and o.oracion == c.oracion and o.n != c.n
        ]
        otras += [e.n for e in elipticas if e.oracion != c.oracion and e.estado == "prueba"]
        sin_saber = [e for e in elipticas if e.oracion == c.oracion and not e.estado]
        oracion_txt = texto[
            (cortes[c.oracion - 1] if c.oracion > 0 else 0) : (
                cortes[c.oracion] if c.oracion < len(cortes) else len(texto)
            )
        ]
        con_resto = hay_resto or bool(_RE_SERIE.search(oracion_txt))
        grande_aca = any(g.oracion == c.oracion for g, _ in grandes)
        suma = c.n + sum(otras)
        if otras or sin_saber or con_resto or grande_aca:
            if (otras and suma == m_total) or any(suma * d == m_total for d in dias_aca):
                afirma_total = True
                continue
            if len(otras) >= 2 and sum(otras) == c.n and not sin_saber and not con_resto:
                totales.append(c.n)  # «15 DOSIS, 5 EN URGENCIAS Y 10 EN PISO»
                continue
            partes.append((c, suma))
            continue
        if any(c.n * d == m_total for d in dias_aca):
            partes.append((c, c.n))  # «3 DOSIS … DURANTE 6 DÍAS»: ¿3 o 3 al día?
            continue
        totales.append(c.n)

    distintos = sorted(set(totales))
    if not distintos:
        if not partes or any(a for _, a in grandes):
            return LecturaDeDosis("nada")
        return LecturaDeDosis("duda", partes[0][0].n)
    if len(distintos) > 1:
        if sum(distintos) == m_total and not partes:
            return LecturaDeDosis("nada")
        return LecturaDeDosis("duda", distintos[-1])
    n = distintos[0]
    if afirma_total:
        return LecturaDeDosis("duda", n)
    if faltan and n + sum(faltan) != m_total and all(n + k != m_total for k in faltan):
        return LecturaDeDosis("duda", n)
    if any(s != n for _, s in partes):
        return LecturaDeDosis("duda", n)
    return LecturaDeDosis("parte", n)
