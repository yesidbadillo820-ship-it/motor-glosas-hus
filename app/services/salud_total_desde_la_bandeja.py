"""Salud Total desde la Bandeja: el archivo de respuesta sale de lo contestado (PN-90).

Yesid, 30-11-2026: «vamos con las de salud total porque con salud total tenemos algo
se reponde por la plataforma de filezilla y se sube el archivo que sale despues de
analizarlo con el boton salud total del motor pero la idea es que todo quede y que lo
puedan hacer desde la bandeja como ya hemos echo tdo».

Hasta hoy la pantalla «Salud Total» leía la notificación (el «…Detalle.txt») y
contestaba cada registro con una plantilla por código, aparte de la Bandeja. La
respuesta que el gestor escribía en la Bandeja, la que va en el PDF, no llegaba al
archivo que se sube a Salud Total.

Aquí el archivo (`RTAGLOSA_900006037_….txt`, el mismo formato) sale de la Bandeja:

1. Cada registro de la notificación se busca en la glosa del libro de su factura, en
   el grupo de renglones que «Analizar todos» contesta junto (MG-24): el mismo código
   de glosa y la misma observación de la entidad. La notificación trae el código de
   4 letras (SO36) y la observación limpia; el libro, el de 6 (SO3601) y la
   observación con el valor pegado al final («…TOPE SOAT$47800»).
2. La respuesta del registro es la de su grupo: el código RE, lo aceptado y la
   «versión corta» del escrito (`version_corta`). Yesid escogió el 30-11-2026
   «Versión corta aparte»: «Para cada grupo, el motor arma un resumen de hasta 500
   letras con lo esencial: no acepta, por qué y la norma. La respuesta larga queda en
   la Bandeja y en el PDF».
3. Lo que no se puede saber no se adivina: si los renglones del registro tienen
   respuestas distintas y ni el valor ni el servicio dicen cuál es la suya, el registro
   queda «sin decidir» y esa factura no sale en el archivo.

Lo que no va en el archivo:
- un registro en $ 0 (Salud Total los manda: 182 en la HUS0000566818 del 30-11). Yesid,
  30-11-2026 (PN-94): «CUANDO VAYAN GLOSAS POR 0 ESAS SE DEBEN QUITAR PORQUE QUIERE
  DECIR QUE ESE ITEM NO SE GLOSO». Antes iban con la respuesta de siempre de la
  pantalla de Salud Total (lo había propuesto Claude) y así se envió el archivo de ese
  día;
- un registro con plata y sin respuesta en la Bandeja deja la factura por fuera, con
  el motivo: una glosa sin contestar en el archivo es una glosa aceptada.

No llama a la IA ni escribe en la base: solo lee.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from app.core.logging_utils import logger
from app.services.salud_total_service import (
    CONCEPTOS,
    OBS_MAX_CARACTERES,
    GlosaSaludTotal,
    a_bytes_portal,
    generar_txt_respuesta,
    leer_notificacion_dict,
)

LIMITE = OBS_MAX_CARACTERES

# ═══════════════════════════════════════════════════════════════════════
#  1 · La versión corta del escrito (500 letras)
# ═══════════════════════════════════════════════════════════════════════

# Lo que dice si el hospital acepta o no. La primera oración que lo diga es la
# posición; casi siempre es la primera del escrito.
_POSICION = re.compile(r"\b(NO\s+ACEPTA|NO\s+SE\s+ACEPTA|RECHAZA|ACEPTA|RATIFICA)\b")
# La petición: la última oración que pide algo.
_PETICION = re.compile(r"\b(SE\s+SOLICITA|SOLICITAMOS|SE\s+EXIGE|SE\s+REQUIERE\s+EL\s+LEVANT)")
# Lo que nombra una norma.
_NORMA = re.compile(
    r"\b(LEY|DECRETO|DEC\.|RESOLUCI[ÓO]N|RES\.|CIRCULAR|ART[ÍI]CULO|ARTS?\.|C[ÓO]DIGO|"
    r"SENTENCIA|ACUERDO|ANEXO\s+T[ÉE]CNICO|MANUAL\s+[ÚU]NICO)\b"
)
# Los datos de contacto y la ventanilla no son argumento: en 500 letras no caben.
_CONTACTO = re.compile(r"@|\bCOMUNICACIONES\b|\bVENTANILLA\b|\bCORREO\s+ELECTR|\bCONTACTO\b")
# Lo que abre una oración y no dice nada por sí solo.
_CONECTOR = re.compile(
    r"^(EN\s+ESE\s+ORDEN\s+DE\s+IDEAS|POR\s+LO\s+EXPUESTO|POR\s+LO\s+ANTERIOR|EN\s+CONSECUENCIA|"
    r"POR\s+LO\s+TANTO|AS[ÍI]\s+LAS\s+COSAS|EN\s+S[ÍI]NTESIS|ADEM[ÁA]S|ASIMISMO|DE\s+OTRA\s+PARTE)"
    r"\s*,\s*"
)
# «POR VALOR OBJETADO DE $ 38.315»: la cifra del grupo. En el archivo cada registro
# lleva su propio valor en su columna; la del grupo, pegada a cada registro, diría
# otra cosa.
_VALOR_OBJETADO = re.compile(
    r",?\s*(?:POR|RESPECTO\s+DEL?|EN\s+CUANT[ÍI]A\s+DE|CON)?\s*(?:UN\s+|EL\s+)?VALOR\s+"
    r"(?:TOTAL\s+)?(?:OBJETADO|GLOSADO)\s*(?:DE|POR|:)?\s*\$\s?[\d.,]+"
)
_CIFRA = re.compile(r"\$\s?([\d.,]+)")
# LO FACTURADO NO ES LA PLATA DEL GRUPO (03-12-2026; visto el 30-11-2026 con la
# HUS0000566818 y la HUS0000568783). En una glosa total lo objetado es igual a lo
# facturado, y la versión corta quitaba también «FACTURADA POR $ 62.200»: quedaba
# «FACTURADA POR.» o «GLOSA CO0601 POR.», y la oración que decía por cuánto se facturó
# —la razón principal— salía entera. Las de 7 grupos se escribieron a mano.
# La cifra se queda cuando la palabra más cercana que tiene delante dice que es lo que
# se facturó o se cobró; lo que se quita es lo que el escrito presenta como objetado.
_FACTURADO_U_OBJETADO = re.compile(
    r"\b(?:(?P<facturado>FACTURAD[OA]S?|FACTUR[ÓO]|COBRAD[OA]S?|COBR[ÓO]|LIQUIDAD[OA]S?|LIQUID[ÓO])"
    r"|(?P<objetado>GLOS\w+|OBJET\w+|OBJECI[ÓO]N\w*|DESCONT\w+|DESCUENT\w+))\b"
)
# «LOS $ 59.800 OBJETADOS»: lo dice detrás.
_OBJETADO_DETRAS = re.compile(r"\s*(?:OBJETAD|GLOSAD)")
# Lo que trae la cifra de la mano y se va con ella: «POR $ X», «POR LA SUMA DE $ X»,
# «EN CUANTÍA DE $ X», «DE $ X». Sin esto quedaba la preposición colgando.
_DE_LA_MANO_DE_LA_CIFRA = re.compile(
    r"(?:,\s*)?\b(?:POR|EN|CON|DE)\s+(?:(?:UN|UNA|EL|LA)\s+)?"
    r"(?:(?:VALOR|SUMA|MONTO|CUANT[ÍI]A|IMPORTE|TOTAL)\s+(?:TOTAL\s+)?(?:DE\s+)?)?$"
)
# La petición sin forma corta se aparta entera solo si es así de breve.
_PETICION_QUE_SE_APARTA = 120
# La petición hasta «EL LEVANTAMIENTO DE LA GLOSA»: lo que va si la entera no cabe.
_PETICION_CORTA = re.compile(
    r"^(.*?\bLEVANTAMIENTO\s+(?:TOTAL\s+)?DE\s+LA\s+(?:GLOSA|OBJECI[ÓO]N)(?:\s+[A-Z]{2}\d{4})?)\b"
)
# Una cita compacta: «ARTÍCULO 57 DE LA LEY 1438 DE 2011», «RES. 2284/2023».
_CITA = re.compile(
    r"\b(?:(?:ART[ÍI]CULOS?|ARTS?\.)\s*\d+[A-Z]?(?:\s*(?:Y|,)\s*\d+[A-Z]?)*\s+(?:DE\s+LA|DEL)\s+)?"
    r"(?:LEY|DECRETO|DEC\.|RESOLUCI[ÓO]N|RES\.|CIRCULAR(?:\s+EXTERNA)?)\s*(?:NO\.\s*)?\d+"
    r"(?:\s*(?:DE|/)\s*\d{4})?"
)


def _en_una_linea(texto: str) -> str:
    return " ".join(str(texto or "").split())


def _el_escrito(html: Optional[str]) -> str:
    """El escrito del dictamen en una línea: el bloque que escribe el motor o la IA,
    sin el encabezado, el recuadro de la tarifa ni los avisos del pie."""
    from app.services.escrito_del_dictamen import escrito_del_dictamen

    texto = escrito_del_dictamen(html)
    if not texto:
        from app.services.aprendizaje_feedback import _extraer_argumento_del_dictamen

        texto = _extraer_argumento_del_dictamen(html or "")
    if not texto:
        from app.utils.html_a_texto import escrito_para_la_entidad

        texto = escrito_para_la_entidad(html or "")
    return _en_una_linea(texto)


def _pesos(texto: str) -> Optional[int]:
    digitos = re.sub(r"[.,]\d{1,2}$", "", texto.strip())
    digitos = re.sub(r"[.,]", "", digitos)
    return int(digitos) if digitos.isdigit() else None


def _es_lo_facturado(oracion: str, cifra: "re.Match[str]") -> bool:
    """¿La cifra va como lo que se facturó («FACTURADA POR $ X») y no como lo objetado?
    Manda la palabra más cercana que tiene delante, en la misma oración."""
    if _OBJETADO_DETRAS.match(oracion.upper(), cifra.end()):
        return False
    cercana = None
    for cercana in _FACTURADO_U_OBJETADO.finditer(oracion[: cifra.start()].upper()):
        pass
    return bool(cercana and cercana.lastgroup == "facturado")


def _las_del_grupo(oracion: str, totales: set[int]) -> list["re.Match[str]"]:
    """Las cifras de la oración que son la plata objetada del grupo."""
    return [
        m
        for m in _CIFRA.finditer(oracion)
        if _pesos(m.group(1)) in totales and not _es_lo_facturado(oracion, m)
    ]


def _sin_la_cifra_del_grupo(oracion: str, totales: set[int]) -> str:
    """La oración sin «POR VALOR OBJETADO DE $ X» y sin otra mención de la plata del
    grupo, con lo que la traía de la mano («POR», «POR LA SUMA DE»)."""
    oracion = _VALOR_OBJETADO.sub("", oracion)
    for cifra in reversed(_las_del_grupo(oracion, totales) if totales else []):
        de_la_mano = _DE_LA_MANO_DE_LA_CIFRA.search(oracion[: cifra.start()].upper())
        desde = de_la_mano.start() if de_la_mano else cifra.start()
        # `_CIFRA` se lleva la coma que sigue («$ 72.900, INTERPUESTA…»): esa se queda.
        coma = "," if cifra.group(1).endswith(",") else ""
        oracion = oracion[:desde] + coma + oracion[cifra.end() :]
    oracion = re.sub(r"\s+([,.;:])", r"\1", oracion)
    return _en_una_linea(oracion.replace(",,", ","))


def _nombra_la_plata_del_grupo(oracion: str, totales: set[int]) -> bool:
    """¿La oración habla de la plata del grupo («LOS $ 160.869.440 OBJETADOS…»)? Sin
    la cifra quedaría coja; en el archivo cada registro lleva la suya. La que dice por
    cuánto se facturó no: esa se queda con su cifra."""
    return bool(_las_del_grupo(_VALOR_OBJETADO.sub("", oracion), totales))


def _oraciones(texto: str) -> list[str]:
    from app.services.dictamen_postprocesor import partir_en_oraciones

    return [o.strip() for o in partir_en_oraciones(texto) if o and o.strip()]


def _cerrar(oracion: str) -> str:
    oracion = oracion.strip().rstrip(",;:")
    return oracion if oracion.endswith((".", "!", "?")) else oracion + "."


def _cortar(oracion: str, cabe: int) -> str:
    """La oración en `cabe` letras, cortada en la última coma que quepa."""
    if len(oracion) <= cabe:
        return oracion
    trozo = oracion[: max(cabe - 1, 0)]
    corte = trozo.rfind(", ")
    if corte < cabe * 0.5:
        corte = trozo.rfind(" ")
    return _cerrar(trozo[: corte if corte > 0 else len(trozo)])


def _citas(texto: str) -> list[str]:
    vistas: list[str] = []
    for m in _CITA.finditer(texto):
        cita = _en_una_linea(m.group(0))
        if cita not in vistas:
            vistas.append(cita)
    return vistas


def version_corta(
    html: Optional[str],
    *,
    valores_del_grupo: Iterable[Any] = (),
    limite: int = LIMITE,
) -> str:
    """El escrito en `limite` letras con lo esencial: si acepta o no, por qué y la norma.

    No escribe nada que el escrito no diga. Escoge oraciones enteras del escrito, en
    este orden de importancia: la posición («ESE HUS NO ACEPTA LA GLOSA…»), la primera
    razón, la que nombra la norma, la petición y las demás razones; y las deja en el
    orden del escrito. Si la oración de la norma no cabe, en su lugar va «NORMA: …» con
    las citas copiadas de ella. Quita los datos de contacto y la plata del grupo: cada
    registro lleva la suya en su columna, y la oración que habla de la del grupo sale.
    Lo que el escrito presenta como facturado («FACTURADA POR $ X») se queda, aunque sea
    igual a lo objetado. La posición va siempre, cortada en una coma si no cabe, y a la
    petición se le aparta el espacio de su forma corta.

    `valores_del_grupo`: lo objetado del grupo (y de cada renglón), para quitar esas
    cifras. Vacío si el escrito no tiene texto."""
    texto = _el_escrito(html)
    if not texto:
        return ""
    totales = {v for v in (_pesos(str(int(round(float(x))))) for x in valores_del_grupo if x) if v}
    crudas = [o for o in _oraciones(texto) if not _CONTACTO.search(o.upper())]
    if not crudas:
        return ""
    mayus = [o.upper() for o in crudas]
    i_pos = next((i for i, o in enumerate(mayus) if _POSICION.search(o)), 0)
    # Fuera de la posición, la oración que habla de la plata del grupo no va.
    vivas = [
        i
        for i in range(len(crudas))
        if i == i_pos or not _nombra_la_plata_del_grupo(crudas[i], totales)
    ]
    oraciones = {i: _cerrar(_sin_la_cifra_del_grupo(crudas[i], totales)) for i in vivas}
    vivas = [i for i in vivas if len(oraciones[i]) > 3]
    if i_pos not in vivas:
        return ""
    i_pet = next((i for i in reversed(vivas) if i > i_pos and _PETICION.search(mayus[i])), None)
    if i_pet is not None:
        oraciones[i_pet] = _cerrar(_CONECTOR.sub("", oraciones[i_pet]))
    medio = [i for i in vivas if i > i_pos and i != i_pet]
    con_norma = [i for i in medio if _NORMA.search(mayus[i])]
    razones = [i for i in medio if i not in con_norma]
    # La norma, entera o, si no cabe, sus citas.
    citas = {i: _citas(mayus[i]) for i in con_norma}
    if not con_norma and _citas(" ".join(mayus)):
        citas[-1] = _citas(" ".join(mayus))
    # El orden de importancia: (dónde va en el escrito, qué texto, la alternativa corta).
    orden: list[tuple[float, str, str]] = [(i_pos, oraciones[i_pos], "")]
    if razones:
        orden.append((razones[0], oraciones[razones[0]], ""))
    if con_norma:
        i = con_norma[0]
        corta = "NORMA: " + "; ".join(citas[i]) + "." if citas[i] else ""
        orden.append((i, oraciones[i], corta))
    if i_pet is not None:
        corta = _PETICION_CORTA.match(oraciones[i_pet].upper())
        orden.append(
            (i_pet, oraciones[i_pet], _cerrar(oraciones[i_pet][: corta.end(1)]) if corta else "")
        )
    orden += [(i, oraciones[i], "") for i in razones[1:] + con_norma[1:]]

    # LA PETICIÓN TIENE SU LUGAR APARTADO (03-12-2026; visto el 30-11-2026 con el SO3601
    # de la HUS0000566818, que salió cortado en las 500 letras y sin «SE SOLICITA EL
    # LEVANTAMIENTO»). Antes entraban la posición, la razón y la norma, y la petición
    # solo si sobraba espacio; y una posición más larga que la casilla salía sola. Ahora
    # se le aparta el espacio de su forma corta, y lo demás se acomoda en lo que queda.
    minima = ""
    if i_pet is not None:
        _entera, _corta = next((t, a) for d, t, a in orden if d == i_pet)
        minima = _corta or (_entera if len(_entera) <= _PETICION_QUE_SE_APARTA else "")
    apartado = len(minima) + 1 if minima else 0
    posicion = oraciones[i_pos]
    if len(posicion) > limite - apartado:  # la posición sola no cabe
        posicion = _cortar(posicion, limite - apartado)
    escogidas: list[tuple[float, str]] = [(i_pos, posicion)]
    largo = len(posicion)
    for donde, texto_entero, alternativa in orden[1:]:
        cabe = limite if donde == i_pet or not apartado else limite - apartado
        for opcion in (texto_entero, alternativa):
            if opcion and largo + 1 + len(opcion) <= cabe:
                escogidas.append((donde, opcion))
                largo += 1 + len(opcion)
                break
        if donde == i_pet:
            apartado = 0  # ya entró (o no cabía ni la corta): lo que sobre es de las demás
    salida = " ".join(t for _, t in sorted(escogidas))
    if not _NORMA.search(salida.upper()) and citas.get(-1):
        sueltas = list(citas[-1])
        while sueltas:
            norma = "NORMA: " + "; ".join(sueltas) + "."
            if len(salida) + 1 + len(norma) <= limite:
                return f"{salida} {norma}"
            sueltas.pop()
    return salida


# ═══════════════════════════════════════════════════════════════════════
#  2 · Cada registro de la notificación, con la respuesta de su grupo
# ═══════════════════════════════════════════════════════════════════════

#: De dónde salió la respuesta de un registro.
DE_LA_BANDEJA = "BANDEJA"
DE_LA_PLANTILLA = "PLANTILLA_VALOR_CERO"
SIN_RESPUESTA = "SIN_RESPUESTA"
SIN_DECIDIR = "SIN_DECIDIR"


def _sin_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def _observacion(texto: Any, codigo: str = "") -> str:
    """La observación de la entidad para comparar: sin el código delante, sin el valor
    pegado al final, en mayúsculas, sin tildes y sin signos."""
    from app.services.respuesta_del_concepto import sin_la_cifra_pegada

    t = sin_la_cifra_pegada(_en_una_linea(str(texto or "").replace("_x000D_", " ")))
    t = re.sub(r"\s*\$\s?[\d.,]+\s*$", "", t)  # también con espacio: «… SOAT $ 47800»
    t = _sin_tildes(t.upper())
    if codigo:
        t = re.sub(rf"^\s*{re.escape(codigo[:4])}\s?\d{{0,2}}\b\s*[-:.]?\s*", "", t)
    t = re.sub(r"[^A-Z0-9 ]+", " ", t)
    return " ".join(t.split())


def _parecidas(a: str, b: str) -> bool:
    """La misma observación, aunque una venga cortada (el DGH corta las largas), sin
    espacios (SANITAS los quita: «SEOBJETAGLUCOSA…») o con el servicio delante (el libro
    de SANITAS: «<servicio>: <observación>»)."""
    a, b = (a or "").replace(" ", ""), (b or "").replace(" ", "")
    if not a or not b:
        return False
    if a == b:
        return True
    corta, larga = sorted((a, b), key=len)
    return len(corta) >= 20 and corta in larga


def _servicio(texto: Any) -> str:
    t = _sin_tildes(str(texto or "").upper())
    # El código del DGH delante («890201 CONSULTA», «19950452-109 HEPARINA»), si lo trae.
    t = re.sub(r"^\s*(?=[A-Z0-9]*\d)[A-Z0-9]+(?:-\d+)?\s+(?=[A-Z])", "", t)
    return " ".join(re.sub(r"[^A-Z0-9 ]+", " ", t).split())


def numero_de_factura(factura: Any) -> str:
    """«HUS0000566818», «HUS566818» y «566818» → «566818»."""
    m = re.search(r"(\d+)\s*$", str(factura or "").strip())
    return (m.group(1).lstrip("0") or "0") if m else ""


@dataclass
class Renglon:
    """Un renglón de la glosa del libro, con la respuesta que tiene en la Bandeja."""

    concepto_id: Optional[int]
    codigo: str
    observacion: str
    servicio: str
    valor: float
    aceptado: float
    codigo_respuesta: str
    corta: str
    motivo: str = ""
    # El escrito entero, en un renglón: lo que va en el Excel de SANITAS (PN-91).
    entero: str = ""

    @property
    def contestado(self) -> bool:
        return bool(self.corta and self.codigo_respuesta and not self.motivo)

    def respuesta(self, texto: str = "corta") -> tuple:
        acepta = (
            "TODO"
            if self.valor and self.aceptado >= self.valor - 0.5
            else ("NADA" if self.aceptado <= 0.5 else "PARTE")
        )
        return (self.codigo_respuesta, acepta, self.entero if texto == "entero" else self.corta)


@dataclass
class Registro:
    """Un registro de la notificación y lo que el archivo dice de él."""

    fila: dict
    origen: str = ""
    codigo_respuesta: str = ""
    aceptado: float = 0.0
    observacion: str = ""
    grupo: str = ""
    motivo: str = ""
    conceptos: list[int] = field(default_factory=list)
    # Lo que el gestor tiene que saber aunque el registro tenga respuesta: por ejemplo, que
    # su renglón en el libro tiene otro código (`_el_del_mismo_servicio_y_valor`).
    nota: str = ""

    @property
    def valor(self) -> float:
        return float(self.fila.get("ValorGlosaTotalxServ") or 0)

    def para_el_archivo(self) -> dict:
        f = self.fila
        return {
            "NumeroRad": f.get("NumeroRad", ""),
            "PrefijoFac": f.get("PrefijoFac", ""),
            "NumeroFac": f.get("NumeroFac", ""),
            "NUMREG": f.get("NUMREG", ""),
            "NombreServicio": f.get("NombreServicio", ""),
            "ValorGlosaTotalxServ": self.valor,
            "CodMotvGlosaGeneral": f.get("CodMotvGlosaGeneral", ""),
            "CodMotvGlosaEspc": f.get("CodMotvGlosaEspc", ""),
            "ValorAceptadoIPS": self.aceptado,
            "Codigo_Respuesta_a_glosas": self.codigo_respuesta,
            "ConceptoRespuesta": concepto_del_codigo(self.codigo_respuesta),
            "Observacion_IPS": self.observacion,
        }


def concepto_del_codigo(codigo: str) -> str:
    """El texto del código de respuesta que pide la casilla «ConceptoRespuesta»: el de
    la pantalla de Salud Total y, si no lo tiene, el del catálogo del motor."""
    from app.services.catalogo_glosas import CODIGOS_RESPUESTA

    codigo = (codigo or "").strip().upper()
    return CONCEPTOS.get(codigo) or CODIGOS_RESPUESTA.get(codigo, "")


def renglones_de_la_bandeja(db: Any, libro: Any) -> list[Renglon]:
    """Los renglones de la glosa del libro con su respuesta en la Bandeja: el código RE,
    lo aceptado y la versión corta del escrito de su grupo. Lo mismo que el robot de
    FOMAG escribe en Horus (`renglones_para_el_portal`), más la versión corta."""
    from app.services import respuesta_del_concepto as rdc

    conceptos = rdc._conceptos_de(db, libro.id)
    portal = rdc.renglones_para_el_portal(db, libro)
    if not conceptos:
        return []
    de_los_conceptos = rdc.manda_lo_de_los_conceptos(libro, conceptos)
    por_id = {r.get("concepto_id"): r for r in portal}
    # La plata de cada grupo, para quitar su cifra de la versión corta.
    por_grupo: dict[tuple, list] = {}
    for c in conceptos:
        por_grupo.setdefault(rdc.llave_del_grupo(c), []).append(float(c.valor_objetado or 0))
    cortas: dict[str, str] = {}
    renglones = []
    for c in conceptos:
        r = por_id.get(c.id) or {}
        html = c.dictamen_html if de_los_conceptos else libro.dictamen
        html = html if rdc._es_escrito(html) else ""
        valores = por_grupo.get(rdc.llave_del_grupo(c), [])
        clave = f"{hash(html)}|{sum(valores)}"
        if html and clave not in cortas:
            cortas[clave] = version_corta(html, valores_del_grupo=[sum(valores), *valores])
        renglones.append(
            Renglon(
                concepto_id=c.id,
                codigo=rdc._codigo_de_glosa(c.codigo_glosa),
                observacion=_observacion(c.observacion_eps, rdc._codigo_de_glosa(c.codigo_glosa)),
                servicio=_servicio(c.cups_descripcion),
                valor=float(c.valor_objetado or 0),
                aceptado=float(r.get("valor_aceptado") or 0),
                codigo_respuesta=str(r.get("codigo_respuesta") or ""),
                corta=cortas.get(clave, "") if html else "",
                motivo=str(r.get("motivo") or ""),
                entero=_el_escrito(html) if html else "",
            )
        )
    return renglones


def _los_del_registro(fila: dict, renglones: list[Renglon]) -> list[Renglon]:
    """Los renglones del libro que pueden ser los de este registro: el mismo código y la
    misma observación (o, si la notificación no trae observación, el texto del motivo)."""
    codigo = (fila.get("CodMotvGlosaEspc") or fila.get("CodMotvGlosaGeneral") or "").upper()
    codigo = re.sub(r"[^A-Z0-9]", "", codigo)
    if len(codigo) < 4:
        return []
    del_codigo = [
        r
        for r in renglones
        if r.codigo.startswith(codigo[:4]) and (len(codigo) < 6 or r.codigo == codigo[:6])
    ]
    textos = [
        t
        for t in (
            _observacion(fila.get("Observaciones"), codigo),
            _observacion(fila.get("DescripcionMotivo"), codigo),
        )
        if t
    ]
    if not textos:
        return del_codigo
    parecidos = [r for r in del_codigo if any(_parecidas(t, r.observacion) for t in textos)]
    return parecidos or del_codigo


def _uno_solo(
    registro: Registro, candidatos: list[Renglon], texto: str = "corta"
) -> Optional[list[Renglon]]:
    """Los renglones que dan la respuesta del registro, si se sabe cuáles."""
    if len({r.respuesta(texto) for r in candidatos}) == 1:
        return candidatos
    for criterio in (
        lambda r: abs(r.valor - registro.valor) <= 0.5,
        lambda r: r.servicio and r.servicio == _servicio(registro.fila.get("NombreServicio")),
    ):
        filtrados = [r for r in candidatos if criterio(r)]
        if filtrados and len({r.respuesta(texto) for r in filtrados}) == 1:
            return filtrados
    return None


def _el_del_mismo_servicio_y_valor(registro: Registro, renglones: list[Renglon]) -> list[Renglon]:
    """El renglón del libro que es el de este registro aunque tenga otro código: el mismo
    servicio y el mismo valor, y uno solo. Vacío si no hay uno solo.

    17-12-2026 (HUS0000581265, SANITAS). La toracostomía cerrada ($ 944.800) llegó en el
    Excel de SANITAS como SO2103 y en DGH, y por eso en el libro, como SO0801. Por el
    código no tenía renglón, el Excel no se llenaba y el correo no salía. El servicio y el
    valor dicen cuál es; si dos renglones los tienen iguales, el motor no escoge."""
    servicio = _servicio(registro.fila.get("NombreServicio"))
    if not servicio or registro.valor <= 0.5:
        return []
    iguales = [
        r for r in renglones if r.servicio == servicio and abs(r.valor - registro.valor) <= 0.5
    ]
    return iguales if len(iguales) == 1 else []


def responder(
    registro: Registro,
    renglones: list[Renglon],
    *,
    texto: str = "corta",
    plantilla: bool = True,
    por_el_servicio: bool = False,
) -> Registro:
    """Le pone a un registro la respuesta de su grupo en la Bandeja, o el motivo.

    `texto`: «corta» (Salud Total, 500 letras) o «entero» (SANITAS, PN-91).
    `plantilla`: el registro en $ 0 sin renglón en el libro va con la respuesta de
    siempre de Salud Total; si no, queda sin respuesta.
    `por_el_servicio` (SANITAS): si el libro no tiene ningún renglón con el código del
    registro, se busca el del mismo servicio y el mismo valor
    (`_el_del_mismo_servicio_y_valor`), y la `nota` dice que el código es otro."""
    candidatos = _los_del_registro(registro.fila, renglones)
    otro_codigo = ""
    if not candidatos and por_el_servicio:
        candidatos = _el_del_mismo_servicio_y_valor(registro, renglones)
        otro_codigo = candidatos[0].codigo if candidatos else ""
    if not candidatos:
        if registro.valor <= 0.5 and plantilla:
            return _con_la_plantilla(registro)
        registro.origen = SIN_RESPUESTA
        registro.motivo = (
            "la glosa del libro no tiene un renglón con ese código y esa observación: "
            "contéstelo en la Bandeja o revise el libro"
        )
        return registro
    sin_contestar = [r for r in candidatos if not r.contestado]
    if sin_contestar:
        registro.origen = SIN_RESPUESTA
        registro.motivo = sin_contestar[0].motivo or "no tiene respuesta en la Bandeja"
        registro.conceptos = [r.concepto_id for r in sin_contestar if r.concepto_id]
        return registro
    elegidos = _uno_solo(registro, candidatos, texto)
    if elegidos is None:
        registro.origen = SIN_DECIDIR
        registro.motivo = (
            f"sus {len(candidatos)} renglones del libro tienen respuestas distintas y ni el "
            "valor ni el servicio dicen cuál es la suya: el motor no la escoge"
        )
        registro.conceptos = [r.concepto_id for r in candidatos if r.concepto_id]
        return registro
    codigo_re, acepta, escrito = elegidos[0].respuesta(texto)
    if acepta == "PARTE":
        unico = [r for r in elegidos if abs(r.valor - registro.valor) <= 0.5]
        if len(unico) != 1:
            registro.origen = SIN_DECIDIR
            registro.motivo = (
                "su grupo acepta una parte, y una aceptación parcial no se reparte entre "
                "registros: contéstelo aparte en la Bandeja"
            )
            registro.conceptos = [r.concepto_id for r in elegidos if r.concepto_id]
            return registro
        registro.aceptado = unico[0].aceptado
    else:
        registro.aceptado = registro.valor if acepta == "TODO" else 0.0
    registro.origen = DE_LA_BANDEJA
    registro.codigo_respuesta = codigo_re
    registro.observacion = escrito
    registro.conceptos = [r.concepto_id for r in elegidos if r.concepto_id]
    registro.grupo = elegidos[0].codigo
    if otro_codigo:
        codigo = registro.fila.get("CodMotvGlosaEspc") or registro.fila.get("CodMotvGlosaGeneral")
        pesos = f"{registro.valor:,.0f}".replace(",", ".")
        registro.nota = (
            f"el renglón {codigo} de la entidad ({registro.fila.get('NombreServicio') or ''}, "
            f"$ {pesos}) va con la respuesta del {otro_codigo} de la Bandeja: el mismo "
            "servicio y el mismo valor, con otro código"
        )
    return registro


def _con_la_plantilla(registro: Registro) -> Registro:
    """Un registro en $ 0 sin renglón en el libro: la respuesta de siempre de la
    pantalla de Salud Total, por familia de código (lo propuso Claude, PN-90)."""
    from app.services.salud_total_ia import _campos_desde

    base = GlosaSaludTotal(_campos_desde(registro.fila), "extemporanea", None).generar_respuesta()
    registro.origen = DE_LA_PLANTILLA
    registro.codigo_respuesta = base["Codigo_Respuesta_a_glosas"]
    registro.observacion = base["Observacion_IPS"]
    registro.aceptado = 0.0
    registro.grupo = (registro.fila.get("CodMotvGlosaEspc") or "").upper()
    return registro


# ═══════════════════════════════════════════════════════════════════════
#  3 · La notificación entera: factura por factura
# ═══════════════════════════════════════════════════════════════════════


def es_de_salud_total(eps: Any) -> bool:
    from app.services.radicacion_eps import portal_de

    return portal_de(str(eps or "")) == "SALUD_TOTAL"


def glosa_del_libro(db: Any, numero: str, de_la_entidad=None) -> Optional[Any]:
    """La glosa del libro de esa factura de la entidad (Salud Total, o la que diga
    `de_la_entidad`): la que tiene sus renglones, no está oculta y, si hay varias, la que
    todavía no se radica; si no, la más nueva."""
    de_la_entidad = de_la_entidad or es_de_salud_total
    from app.models.db import ConceptoGlosaRecord, GlosaRecord
    from app.services.radicacion_eps import esta_radicada_ante_la_entidad

    candidatas = [
        g
        for g in db.query(GlosaRecord)
        .filter(GlosaRecord.factura.like(f"%{numero}"))
        .order_by(GlosaRecord.id.desc())
        .all()
        if numero_de_factura(g.factura) == numero
        and de_la_entidad(g.eps)
        and not getattr(g, "responde_concepto_id", None)
        and (g.estado or "") != "DUPLICADA_OCULTA"
    ]
    if not candidatas:
        return None
    con_renglones = {
        r[0]
        for r in db.query(ConceptoGlosaRecord.glosa_id)
        .filter(ConceptoGlosaRecord.glosa_id.in_([g.id for g in candidatas]))
        .distinct()
    }
    candidatas = [g for g in candidatas if g.id in con_renglones] or candidatas
    return next((g for g in candidatas if not esta_radicada_ante_la_entidad(g)), candidatas[0])


def es_ratificada(glosa: Any) -> bool:
    """¿La glosa es de la ratificación? Su archivo lleva el «_2», como en la pantalla de
    Salud Total."""
    return any(
        "RATIF" in str(getattr(glosa, campo, "") or "").upper()
        for campo in ("etapa", "etapa_recepcion", "estado")
    )


def el_escrito_no_sale(db: Any, libro: Any) -> Optional[str]:
    """Por qué el escrito de la glosa del libro no puede ir todavía en el archivo de la
    entidad, o None. Es la misma regla del envío por correo y del robot: el escrito NO
    LISTO PARA RADICAR, el borrador del piloto sin liberar o el que no pasa los frenos
    de hoy (`envio_de_la_respuesta.lo_que_frena_el_escrito`). No guarda nada.

    PN-92 (30-11-2026): con la HUS0000570465 de SANITAS, el Excel se dejaba bajar
    lleno con un escrito que el motor había dejado NO LISTO."""
    from app.services.envio_de_la_respuesta import lo_que_frena_el_escrito

    return lo_que_frena_el_escrito(db, libro)


def armar(
    db: Any,
    notificacion: bytes,
    *,
    facturas: Optional[Iterable[str]] = None,
    usuario: Any = None,
) -> dict:
    """Arma la respuesta de la notificación de Salud Total con lo contestado en la Bandeja.

    Devuelve un resumen por factura (cuántos registros, cuánta plata, de dónde sale cada
    respuesta, qué falta) y las filas del archivo de las facturas que están completas.
    `facturas`: solo esas (por el número, sin ceros); por defecto, todas las completas.
    `usuario`: un gestor solo arma las facturas que tiene asignadas (PN-65)."""
    from app.services import asignacion_de_facturas

    filas, avisos = leer_notificacion_dict(notificacion)
    if not filas:
        return {
            "facturas": [],
            "respuestas": [],
            "avisos": avisos or ["La notificación no trae registros."],
        }
    escogidas = {numero_de_factura(f) for f in facturas} if facturas is not None else None
    por_factura: dict[str, list[dict]] = {}
    for f in filas:
        por_factura.setdefault(numero_de_factura(f.get("NumeroFac")), []).append(f)

    resumen: list[dict] = []
    respuestas: list[dict] = []
    for numero, registros_crudos in por_factura.items():
        libro = glosa_del_libro(db, numero)
        # PN-94 (Yesid, 30-11-2026): «CUANDO VAYAN GLOSAS POR 0 ESAS SE DEBEN QUITAR
        # PORQUE QUIERE DECIR QUE ESE ITEM NO SE GLOSO». No van en el archivo.
        todos = [Registro(fila=f) for f in registros_crudos]
        registros = [r for r in todos if r.valor > 0.5]
        en_cero_fuera = len(todos) - len(registros)
        ajena = (
            libro is not None
            and usuario is not None
            and not asignacion_de_facturas.es_suya(usuario, libro)
        )
        if libro is None or ajena:
            for r in registros:
                r.origen = SIN_RESPUESTA
                r.motivo = (
                    "la factura está asignada a otro gestor"
                    if ajena
                    else "la factura no está en la Bandeja"
                )
            renglones: list[Renglon] = []
        else:
            try:
                renglones = renglones_de_la_bandeja(db, libro)
            except Exception:  # noqa: BLE001 — una factura rota no tumba la notificación
                logger.exception(f"Salud Total: los renglones de la glosa {libro.id}")
                db.rollback()
                renglones = []
            for r in registros:
                responder(r, renglones)
            # PN-92: con todo contestado, el escrito todavía tiene que poder salir. Lo que
            # falta registro por registro se dice primero, porque es más preciso.
            if not any(r.origen in (SIN_RESPUESTA, SIN_DECIDIR) for r in registros):
                freno = el_escrito_no_sale(db, libro)
                for r in registros if freno else ():
                    r.origen = SIN_RESPUESTA
                    r.motivo = freno
        problemas = [r for r in registros if r.origen in (SIN_RESPUESTA, SIN_DECIDIR)]
        prefijo = (registros_crudos[0].get("PrefijoFac") or "").strip()
        # Una factura con todos sus registros en $ 0 no tiene glosa que contestar.
        solo_en_cero = not registros
        completa = libro is not None and not ajena and not problemas and not solo_en_cero
        incluida = completa and (escogidas is None or numero in escogidas)
        resumen.append(
            {
                "factura": getattr(libro, "factura", None) or f"{prefijo}{numero}",
                "numero": numero,
                "glosa_id": getattr(libro, "id", None),
                "radicado_salud_total": registros_crudos[0].get("NumeroRad") or "",
                "registros": len(todos),
                "valor": sum(r.valor for r in registros),
                "de_la_bandeja": sum(1 for r in registros if r.origen == DE_LA_BANDEJA),
                "en_cero_con_plantilla": sum(1 for r in registros if r.origen == DE_LA_PLANTILLA),
                "en_cero_fuera": en_cero_fuera,
                "solo_en_cero": solo_en_cero,
                "aceptado": sum(r.aceptado for r in registros),
                "completa": completa,
                "incluida": incluida,
                "problemas": [
                    {
                        "numreg": r.fila.get("NUMREG") or "",
                        "codigo": r.fila.get("CodMotvGlosaEspc") or "",
                        "servicio": (r.fila.get("NombreServicio") or "")[:120],
                        "valor": r.valor,
                        "motivo": r.motivo,
                    }
                    for r in problemas[:50]
                ],
                "cuantos_problemas": len(problemas),
                "grupos": _grupos(registros),
            }
        )
        if incluida:
            respuestas += [r.para_el_archivo() for r in registros]
    return {"facturas": resumen, "respuestas": respuestas, "avisos": avisos}


def _grupos(registros: list[Registro]) -> list[dict]:
    """Lo que va en el archivo, una línea por respuesta distinta: para que el gestor lea
    la versión corta antes de subirlo."""
    vistos: dict[tuple, dict] = {}
    for r in registros:
        if r.origen not in (DE_LA_BANDEJA, DE_LA_PLANTILLA):
            continue
        clave = (r.grupo, r.codigo_respuesta, r.observacion, r.origen)
        g = vistos.setdefault(
            clave,
            {
                "codigo_glosa": r.grupo,
                "codigo_respuesta": r.codigo_respuesta,
                "observacion": r.observacion,
                "letras": len(r.observacion),
                "de_la_plantilla": r.origen == DE_LA_PLANTILLA,
                "registros": 0,
                "valor": 0.0,
                "aceptado": 0.0,
            },
        )
        g["registros"] += 1
        g["valor"] += r.valor
        g["aceptado"] += r.aceptado
    return list(vistos.values())


def el_archivo(respuestas: list[dict]) -> bytes:
    """El TXT para Salud Total, como lo arma la pantalla de Salud Total (cp1252)."""
    return a_bytes_portal(generar_txt_respuesta(respuestas))


def nombre_del_archivo(ratificada: bool = False, hoy=None) -> str:
    """`RTAGLOSA_900006037_DDMMAAAA_1.txt` (el «_2» para la ratificada), como la
    pantalla de Salud Total. Qué número va al final lo pregunta P-273."""
    from app.core.tz import ahora_bogota
    from app.services.salud_total_service import NIT_HUS

    dia = (hoy or ahora_bogota()).strftime("%d%m%Y")
    return f"RTAGLOSA_{NIT_HUS}_{dia}_{'2' if ratificada else '1'}.txt"
