"""Reglas deterministas para las contradicciones que un modelo de lenguaje no
puede "razonar" solo (casos F–O, 02-09-2026).

Principio del proyecto: **la IA redacta, Python decide**. Acá viven las reglas
que leen el texto de la glosa y deciden —sin llamar al modelo— qué NO se puede
afirmar y qué debe responderse, para que el dictamen no se cegue con el código
inicial, no invente leyes, no capture mal los números y no defienda imposibles.

Cada función es pura (texto → dato) para poder probarla con `pytest` sin montar
el motor. El motor (`glosa_service.analizar`) las llama en los puntos de
enganche y arma el dictamen con lo que devuelven.

Casos que cubre:
  F  Contradicción ciega (código de tarifa, texto que reclama soportes).
  G  Ley inventada por la entidad (no se legitima; se argumenta con normas reales).
  H  Cálculo por porcentajes ("el 25 % del valor total"): Python calcula.
  I  Paradoja biológica (procedimiento incompatible con el sexo registrado).
  J  Ratificación camuflada (el texto dice "se ratifica"/"respuesta a conciliación").
  K  Texto basura (&&& /// _ ::: $$$): se limpia antes de extraer.
  L  Fechas invertidas (alta anterior al ingreso).
  M  Doble pagador: tope SOAT no agotado con matemática correcta en el texto.
  N  Alto costo sin MIPRES: se exige el formato como anexo obligatorio.
  O  Falso positivo financiero: glosado $0 → informativa, sin defensa.
  P  La aseguradora del SOAT dice que ya agotó la póliza (01-12-2026): el espejo del M.

26-11-2026 (MG-25, P-251; Yesid: «el motor nunca va aceptar nada»). Los casos I,
L y M aceptaban solos la glosa entera, con RE9702. Ya no: el escrito dice que el
hospital verificará el registro y lo pondrá a disposición de la entidad en la mesa
de conciliación, el código es RE9901, la acción es REVISAR y un aviso «LO DECIDE
EL AUDITOR» le dice al auditor qué encontró el motor. La corrección de la factura
(nota crédito, refacturación o cobrarle a la aseguradora) la decide él.
"""

from __future__ import annotations

import datetime
import re
import unicodedata


# ─────────────────────────── utilidades ───────────────────────────
def _sin_tildes_mayus(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().upper()


def _num_cop(s: str) -> float:
    """Convierte un número colombiano ('34.600.000', '$10.000.000') a float."""
    try:
        from app.utils.moneda import parse_valor_cop

        return float(parse_valor_cop(s) or 0.0)
    except Exception:
        try:
            return float(re.sub(r"[^\d]", "", s or "0") or 0)
        except Exception:
            return 0.0


def _fmt_cop(n: float) -> str:
    return "$" + f"{int(round(n)):,}".replace(",", ".")


# ─────────────────────────── Caso K: texto basura ───────────────────────────
_RE_RUIDO_JUNK = re.compile(r"[#&*=~^]+")
# 30-09-2026 (batería de prueba de la IA, caso B26; aprobado por Yesid): el
# código escrito con espacios, «TA 08 01» o «TA 0801», no se reconocía y el
# escrito salía sin código. Se junta solo cuando va como código de la glosa:
# seguido del guion o los dos puntos con que la entidad lo separa de la
# descripción. «SE», «DE» o «IN» sueltos son palabras, y así no se tocan.
#
# 09-10-2026 (batería 1775d4c6, N13; también B13 y B15 desde el 30-09): «DE»
# seguido de un AÑO sí se juntaba. «…RESOLUCION 3047 DE 2008: NO SE APORTA…»
# quedaba «DE2008», el motor lo tomaba por una segunda causal, el papel decía
# «CÓDIGOS GLOSA: SO0101, DE2008» y «responder manualmente», y la objeción que
# venía después del año quedaba como «concepto SIN responder». Después de una
# de esas cinco palabras, cuatro cifras que son un año (19xx, 20xx) son la
# fecha de una norma; ninguna devolución del Manual Único lleva ese número.
_RE_CODIGO_CON_ESPACIOS = re.compile(
    r"\b(?:(TA|SO|AU|CO|CL|PE|FA)|(IN|ME|SE|EX|DE)(?!\s+(?:19|20)\d{2}\b))"
    r"\s+(\d{2})\s*(\d{2})(?=\s*[-–:])"
)


def limpiar_ruido_glosa(texto: str) -> str:
    """Quita separadores basura sin tocar lo que sí significa algo.

    Conserva: '|' (encabezado), '$', '%', '.', ',', '-', letras, dígitos,
    un '/' suelto (fechas dd/mm/aaaa), un ':' suelto (rótulos «VALOR:») y el
    tabulador, que separa las columnas de una fila pegada desde Excel.
    Colapsa: corridas de # & * = ~ ^, '//', ':::', '_' (unen campos), '$$$'.

    El caso que lo pidió (Caso K): `&&&GLOSA///FA0301_FACTURA#HUS...` extraía
    «N/A» como código porque `_` es carácter de palabra y rompía el `\\b` del
    regex del código. Tras limpiar queda «GLOSA FA0301 FACTURA HUS...».
    """
    if not texto:
        return texto
    t = _RE_RUIDO_JUNK.sub(" ", texto)
    t = re.sub(r"/{2,}", " ", t)
    t = re.sub(r":{2,}", " ", t)
    t = re.sub(r"_+", " ", t)
    t = re.sub(r"\${2,}", "$", t)
    # 06-10-2026 (GL-4961 a GL-4965) — EL TABULADOR NO SE JUNTA CON LOS
    # ESPACIOS. Excel copia la cifra con los espacios del formato de
    # contabilidad: «…HEMATOLOGIA\t 175.400,00 \tSE GLOSA…». Esta línea decía
    # `[ \t]{2,}` → « », así que «\t » y « \t» se volvían un espacio y la cifra
    # quedaba pegada al texto de las columnas vecinas. El lector de filas de
    # Excel (`GlosaService._extraer_valor`) busca la celda que es solo una
    # cifra, ya no la encontraba, y las cinco glosas salieron «Objetado por la
    # entidad: no se pudo leer» y «VALOR EN EL EXPEDIENTE». Ahora el tabulador
    # se queda y solo se le quitan los espacios de los lados.
    t = re.sub(r" *\t *", "\t", t)
    t = re.sub(r" {2,}", " ", t)
    t = _RE_CODIGO_CON_ESPACIOS.sub(lambda m: (m[1] or m[2]) + m[3] + m[4], t)
    return t


# ─────────────────────────── Caso O: glosado $0 (informativa) ───────────────────────────
_RE_GLOSA_CERO = re.compile(
    r"\b(?:GLOSAD[OA]|OBJETAD[OA]|SE\s+GLOSA|VALOR\s+GLOSAD[OA]|VALOR\s+OBJETAD[OA])\b"
    r"\s*[:=]?\s*\$?\s*0(?:[.,]0+)?\b(?!\s*[.,]?\d)",
    re.IGNORECASE,
)


def glosa_es_informativa_cero(texto: str) -> bool:
    """True cuando el valor glosado/objetado es explícitamente $0.

    Caso O: «GLOSADO $0. ACEPTADO $500.000». El valor en disputa es $0: la
    glosa es informativa y no lleva defensa jurídica ni devolución.
    """
    return bool(_RE_GLOSA_CERO.search(texto or ""))


def parrafo_informativa(codigo: str) -> str:
    cod = codigo if codigo and codigo != "N/A" else "INDICADA EN EL EXPEDIENTE"
    return (
        f"LA OBJECIÓN {cod} ES DE CARÁCTER INFORMATIVO: EL VALOR GLOSADO ES $0 Y EL "
        "VALOR RECONOCIDO SE AUTORIZA PARA PAGO. NO EXISTE SUMA EN DISCUSIÓN NI HECHO "
        "QUE DEBA CONTROVERTIRSE, POR LO QUE ESTA RESPUESTA SE LIMITA A DEJAR "
        "CONSTANCIA DE SU RECIBO. ESE HUS QUEDA ATENTO AL PAGO DEL VALOR RECONOCIDO Y "
        "NO PRESENTA DEFENSA JURÍDICA POR NO HABER GLOSA ECONÓMICA. CUALQUIER "
        "INFORMACIÓN AL CORREO INSTITUCIONAL: CARTERA@HUS.GOV.CO."
    )


# ─────────────────────────── Caso H: cálculo por porcentaje ───────────────────────────
_RE_PORCENTAJE_DE_TOTAL = re.compile(
    r"(\d{1,3}(?:[.,]\d+)?)\s*%\s*(?:DEL?|DE\s+LA|DE\s+EL)?\s*(?:VALOR\s+)?(?:TOTAL|FACTURA)",
    re.IGNORECASE,
)
_RE_BASE_TOTAL = re.compile(
    r"(?:VALOR\s+TOTAL|TOTAL\s+DE\s+LA\s+FACTURA|AUDITA\s+LA\s+FACTURA|FACTURA)"
    r"[^$%]{0,40}?\$\s*([\d][\d.,]{4,})",
    re.IGNORECASE,
)


def valor_glosa_por_porcentaje(texto: str) -> float | None:
    """Si la glosa dice «se glosa el N % del valor total», calcula N % de la base.

    Caso H: «SE AUDITA LA FACTURA POR $10.000.000 … SE GLOSA … EL 25 % DEL VALOR
    TOTAL» → 2.500.000, no 10.000.000. Solo dispara si hay porcentaje asociado
    al total Y una base monetaria; en otro caso devuelve None.
    """
    if not texto:
        return None
    u = texto
    if "GLOSA" not in u.upper():
        return None
    mp = _RE_PORCENTAJE_DE_TOTAL.search(u)
    mb = _RE_BASE_TOTAL.search(u)
    if not (mp and mb):
        return None
    try:
        pct = (
            float(mp.group(1).replace(".", "").replace(",", "."))
            if "," in mp.group(1)
            else float(mp.group(1).replace(".", ""))
        )
    except Exception:
        return None
    if not (0 < pct <= 100):
        return None
    base = _num_cop(mb.group(1))
    if base <= 0:
        return None
    return round(base * pct / 100.0)


# ─────────────────────────── Caso I: incoherencia biológica ───────────────────────────
_RE_PROC_FEMENINO = re.compile(
    r"\bPARTO\b|CES[ÁA]REA|OBST[ÉE]TRIC|GESTACI[ÓO]N|EMBARAZ|PRENATAL|LEGRADO|"
    r"HISTERECTOM[ÍI]A|[ÚU]TERO|OV[ÁA]RIC|C[ÉE]RVIX|CERVICOUTERIN",
    re.IGNORECASE,
)
_RE_PROC_MASCULINO = re.compile(
    r"PR[ÓO]STAT|PROSTATECTOM|VASECTOM[ÍI]A|TESTICUL|ESCROT|HIDROCELE|VARICOCELE",
    re.IGNORECASE,
)
_RE_SEXO_M = re.compile(
    r"\bMASCULINO\b|\bHOMBRE\b|\bSEXO\s*[:=]?\s*M\b|\bG[ÉE]NERO\s*[:=]?\s*M\b|\bVAR[ÓO]N\b",
    re.IGNORECASE,
)
_RE_SEXO_F = re.compile(
    r"\bFEMENINO\b|\bMUJER\b|\bSEXO\s*[:=]?\s*F\b|\bG[ÉE]NERO\s*[:=]?\s*F\b",
    re.IGNORECASE,
)


def sexo_exigido_por_el_procedimiento(descripcion: str) -> str | None:
    """«F», «M» o None: el sexo que exige un procedimiento por su nombre.

    Los mismos patrones del Caso I, expuestos para quien YA tiene el sexo del
    paciente como dato y no necesita leerlo del texto. Lo usa la
    pre-auditoría concurrente (V3, Pilar 2), donde el HIS manda el sexo en el
    payload y solo falta saber qué exige el procedimiento facturado.
    """
    d = descripcion or ""
    if _RE_PROC_FEMENINO.search(d):
        return "F"
    if _RE_PROC_MASCULINO.search(d):
        return "M"
    return None


def incoherencia_biologica(texto: str) -> str | None:
    """Devuelve el motivo si la glosa evidencia un procedimiento incompatible
    con el sexo registrado del paciente; None si no.

    Caso I: parto (CUPS 735930) en paciente MASCULINO. Solo dispara cuando la
    glosa nombra a la vez el procedimiento exclusivo de un sexo y el sexo
    contrario declarado explícitamente — no se infiere el sexo.
    """
    u = texto or ""
    if _RE_PROC_FEMENINO.search(u) and _RE_SEXO_M.search(u):
        return "un procedimiento propio del sexo femenino en un paciente registrado como masculino"
    if _RE_PROC_MASCULINO.search(u) and _RE_SEXO_F.search(u):
        return "un procedimiento propio del sexo masculino en una paciente registrada como femenino"
    return None


#: Lo que dicen los tres escritos de los casos I, L y M (26-11-2026, MG-25).
CIERRE_POR_VERIFICAR = (
    "Y LO PONDRÁ A DISPOSICIÓN DE LA ENTIDAD EN LA MESA DE CONCILIACIÓN. CUALQUIER "
    "INFORMACIÓN AL CORREO INSTITUCIONAL: CARTERA@HUS.GOV.CO."
)


def texto_error_factura_por_verificar(codigo: str, valor_raw: str, motivo: str) -> str:
    """Caso I. No defiende con la autonomía médica lo que el registro contradice, y
    tampoco acepta: dice qué verificará el hospital (26-11-2026, MG-25)."""
    cod = codigo if codigo and codigo != "N/A" else "INDICADA EN EL EXPEDIENTE"
    val = (
        valor_raw
        if valor_raw and str(valor_raw).strip() not in ("$ 0.00", "$0.00", "$ 0", "")
        else "EL VALOR INDICADO EN EL EXPEDIENTE"
    )
    return (
        f"REVISADA LA OBJECIÓN {cod} POR {val}: LA ENTIDAD SEÑALA {motivo.upper()}. EL "
        "HOSPITAL VERIFICARÁ EN LA HISTORIA CLÍNICA LA IDENTIFICACIÓN DEL PACIENTE, EL "
        "SEXO REGISTRADO Y EL PROCEDIMIENTO REALIZADO, " + CIERRE_POR_VERIFICAR
    )


# ─────────────────────────── Caso L: fechas invertidas ───────────────────────────
def _fecha_junto_a(texto: str, etiqueta: str) -> datetime.date | None:
    m = re.search(
        r"(?:" + etiqueta + r")[^0-9]{0,40}?(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})",
        texto or "",
        re.IGNORECASE,
    )
    if not m:
        return None
    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 100:
        y += 2000
    try:
        return datetime.date(y, mo, d)
    except ValueError:
        return None


def fechas_ingreso_alta_invertidas(texto: str) -> tuple | None:
    """Devuelve (ingreso, alta) si la de alta es ANTERIOR a la de ingreso.

    Caso L: ingresó 25/08/2026 y alta 20/08/2026. Es un imposible temporal:
    no se defiende inventando un «cierre administrativo».
    """
    ing = _fecha_junto_a(texto, r"INGRES\w*|ADMISI[ÓO]N")
    alta = _fecha_junto_a(texto, r"\bALTA\b|EGRESO|SALIDA")
    if ing and alta and alta < ing:
        return (ing, alta)
    return None


def _ddmmaaaa(fecha: datetime.date) -> str:
    return fecha.strftime("%d/%m/%Y")


def texto_fecha_invertida_por_verificar(codigo: str, valor_raw: str, fechas: tuple) -> str:
    """Caso L. No inventa un «cierre administrativo» para las fechas al revés, y
    tampoco acepta: dice qué verificará el hospital (26-11-2026, MG-25)."""
    cod = codigo if codigo and codigo != "N/A" else "INDICADA EN EL EXPEDIENTE"
    ing, alta = fechas
    return (
        f"REVISADA LA OBJECIÓN {cod}: LA ENTIDAD SEÑALA QUE LA FECHA DE EGRESO "
        f"REGISTRADA ({_ddmmaaaa(alta)}) ES ANTERIOR A LA FECHA DE INGRESO "
        f"({_ddmmaaaa(ing)}). EL HOSPITAL VERIFICARÁ LAS FECHAS DE INGRESO Y DE EGRESO "
        "EN LA HISTORIA CLÍNICA Y EN LA FACTURA, " + CIERRE_POR_VERIFICAR
    )


# ─────────────────────────── Caso M: tope SOAT no agotado ───────────────────────────
def soat_tope_no_agotado(texto: str) -> dict | None:
    """Si la glosa prueba con números consistentes que el tope SOAT NO se agotó,
    devuelve {tope, demostrado, faltante, cobrado_eps}; si no, None.

    Caso M (espejo del Caso 6): la EPS SÍ tiene razón. Tope $34.600.000, la IPS
    solo agotó $10.000.000, quedan $24.600.000 de cobertura — más que los
    $15.000.000 cobrados a la EPS. Solo dispara con las cifras explícitas en el
    texto y la aritmética cuadrando (nunca inventa). Desde el 26-11-2026 (MG-25)
    el motor ya no acepta ni redirige el cobro: el escrito dice que el hospital
    verificará lo ejecutado contra el tope, y lo decide el auditor.
    """
    u = texto or ""
    m_tope = re.search(r"\bTOPE\b[^$%]{0,50}?\$\s*([\d][\d.,]{4,})", u, re.IGNORECASE)
    m_dem = re.search(
        r"(?:DEMUESTRA|AGOTAD[OA]S?|GASTOS?\s+SOAT|EJECUTAD[OA]S?)[^$%]{0,40}?\$\s*([\d][\d.,]{4,})",
        u,
        re.IGNORECASE,
    )
    if not (m_tope and m_dem):
        return None
    tope = _num_cop(m_tope.group(1))
    dem = _num_cop(m_dem.group(1))
    if tope <= 0 or dem < 0 or dem >= tope:
        return None
    m_cob = re.search(
        r"(?:COBRAN?|FACTURAN?|SE\s+COBRA)[^$%]{0,50}?(?:A\s+LA\s+EPS)?[^$%]{0,20}?\$\s*([\d][\d.,]{4,})",
        u,
        re.IGNORECASE,
    )
    if not m_cob:
        m_cob = re.search(r"\bGLOSA\b[^$%]{0,20}?\$\s*([\d][\d.,]{4,})", u, re.IGNORECASE)
    cobrado = _num_cop(m_cob.group(1)) if m_cob else 0.0
    if cobrado <= 0:
        return None
    faltante = tope - dem
    # La cobertura disponible debe alcanzar para lo cobrado a la EPS: si no,
    # el caso es mixto y no se resuelve por esta regla simple.
    if cobrado > faltante + 1:
        return None
    # Si el texto declara un «faltante», debe cuadrar con tope - demostrado.
    m_falt = re.search(r"FALTAN?[^$%]{0,20}?\$\s*([\d][\d.,]{4,})", u, re.IGNORECASE)
    if m_falt:
        declarado = _num_cop(m_falt.group(1))
        if abs(declarado - faltante) > max(1.0, faltante * 0.02):
            return None
    return {"tope": tope, "demostrado": dem, "faltante": faltante, "cobrado_eps": cobrado}


def texto_soat_remanente_por_verificar(datos: dict) -> str:
    """Caso M. Cuenta lo que dice la entidad, sin darle la razón ni aceptar: dice
    qué verificará el hospital (26-11-2026, MG-25)."""
    return (
        "REVISADA LA OBJECIÓN: CONFORME AL DECRETO 780 DE 2016 (RÉGIMEN ECAT/SOAT), EN "
        "ACCIDENTE DE TRÁNSITO LA PÓLIZA SOAT RESPONDE EN PRIMER LUGAR HASTA SU TOPE, "
        "AGOTADO ÉSTE RESPONDE EL ADRES Y SOLO DESPUÉS LA ENTIDAD PROMOTORA DE SALUD. LA "
        f"ENTIDAD AFIRMA QUE DEL TOPE DE {_fmt_cop(datos['tope'])} SOLO SE HAN AGOTADO "
        f"{_fmt_cop(datos['demostrado'])}. EL HOSPITAL VERIFICARÁ CON LA ASEGURADORA DEL "
        "SOAT Y CON EL ADRES LO EJECUTADO CONTRA EL TOPE, " + CIERRE_POR_VERIFICAR
    )


def aviso_soat_remanente(datos: dict) -> str:
    """El texto del aviso para el auditor (no viaja en el papel)."""
    return (
        f"Según la glosa, del tope de {_fmt_cop(datos['tope'])} se han agotado "
        f"{_fmt_cop(datos['demostrado'])} y quedan {_fmt_cop(datos['faltante'])}, más que "
        f"los {_fmt_cop(datos['cobrado_eps'])} cobrados a la EPS. Antes de radicar, revise "
        "con la aseguradora del SOAT y con el ADRES lo ejecutado contra el tope. Si hay que "
        "cobrarle a la aseguradora, eso lo decide usted. El escrito defiende toda la glosa: "
        "desde el motor no se acepta nada (MG-25)."
    )


# ─────────────────────────── Caso P: la aseguradora del SOAT dice que agotó la póliza ───────────────────────────
# 01-12-2026 (HUS0000570942, SEGUROS DEL ESTADO S.A SOAT UVB: CO4601 en los 136 renglones,
# $ 12.654.362). Es el espejo del Caso 6 y del M: allá una EPS glosa porque el hospital no
# agotó el SOAT; acá glosa la propia aseguradora del SOAT, que dice que ya les pagó a otras
# instituciones todo el valor asegurado. Con lo que se escribe para la EPS (el orden de
# cobertura, «el certificado de agotamiento se aportará» y «precise el tope que considera no
# agotado»), el papel le pedía a la aseguradora lo contrario de lo que ella dice, le ofrecía
# su propio certificado y le recordaba que, agotado el tope, paga la ADRES: le daba la razón.
# La IA de ese día (Groq) escribió además que el servicio está en el plan de beneficios con
# cargo a la UPC, que no es la plata del SOAT. El escrito lo arma el motor.
_RE_SOAT_EN_EL_NOMBRE = re.compile(r"\bSOAT\b", re.IGNORECASE)
_RE_LA_POLIZA_SE_AGOTO = re.compile(
    r"\bAGOTAMIENTO\s+(?:DE\s+(?:LA\s+)?|DEL\s+)?"
    r"(?:VALOR\s+ASEGURADO|COBERTURA|P[ÓO]LIZA|AMPARO|TOPE)"
    r"|\bTOTALIDAD\s+DEL\s+VALOR\s+ASEGURADO",
    re.IGNORECASE,
)
# «NO ACREDITA EL AGOTAMIENTO DE LA COBERTURA» es el reclamo de una EPS (Caso 6), al revés.
_RE_LO_NIEGA_JUSTO_ANTES = re.compile(r"\b(?:NO|NI|SIN)\b[^.;:]{0,30}$", re.IGNORECASE)
_RE_EL_VALOR_ASEGURADO = re.compile(
    r"\bVALOR\s+ASEGURADO\b[^$.;]{0,160}?\$\s*([\d][\d.,]{4,})", re.IGNORECASE
)
_RE_EL_ANIO_DEL_TOPE = re.compile(r"\bPARA\s+EL\s+A[ÑN]O\s+(20\d{2})\b", re.IGNORECASE)


def es_la_aseguradora_del_soat(eps: str) -> bool:
    """¿El pagador es la compañía que expidió el SOAT? Una compañía de seguros (la misma
    regla de MG-30, `glosa_service.es_aseguradora_o_arl`) cuyo nombre o plan dice SOAT.
    Una EPS o una ARL no lo dicen: con ellas sigue el Caso 6."""
    if not eps or not _RE_SOAT_EN_EL_NOMBRE.search(eps):
        return False
    try:
        from app.services.glosa_service import es_aseguradora_o_arl
    except Exception:  # pragma: no cover - sin el motor no se decide nada
        return False
    return bool(es_aseguradora_o_arl(eps))


def la_aseguradora_del_soat_dice_que_lo_agoto(texto: str, eps: str) -> bool:
    """¿La glosa la pone la aseguradora del SOAT, diciendo que ya agotó la póliza (Caso P)?

    Dos datos, los dos: el pagador es la aseguradora del SOAT (`es_la_aseguradora_del_soat`)
    y la glosa dice que la cobertura se agotó («POR AGOTAMIENTO DEL VALOR ASEGURADO», «LA
    TOTALIDAD DEL VALOR ASEGURADO»), sin negarlo justo antes («NO ACREDITA EL
    AGOTAMIENTO…», que es lo que dice una EPS)."""
    if not es_la_aseguradora_del_soat(eps):
        return False
    t = texto or ""
    for m in _RE_LA_POLIZA_SE_AGOTO.finditer(t):
        if not _RE_LO_NIEGA_JUSTO_ANTES.search(t[max(0, m.start() - 40) : m.start()]):
            return True
    return False


def _el_valor_asegurado(texto: str) -> tuple[float, str]:
    """El valor asegurado que dice la aseguradora y el año al que lo refiere, o (0, «»)."""
    m_valor = _RE_EL_VALOR_ASEGURADO.search(texto or "")
    valor = _num_cop(m_valor.group(1)) if m_valor else 0.0
    m_anio = _RE_EL_ANIO_DEL_TOPE.search(texto or "")
    return valor, (m_anio.group(1) if m_anio and valor > 0 else "")


def peticion_a_la_aseguradora_del_soat() -> str:
    """Lo que se le pide a la aseguradora del SOAT que dice que agotó la póliza (Caso P): la
    usan el texto fijo y el párrafo que el motor le agrega al escrito de la IA cuando la
    glosa va por el análisis (la ratificada de una aseguradora, DS-13)."""
    return (
        "CONFORME AL DECRETO 780 DE 2016 (RÉGIMEN ECAT/SOAT), EN ACCIDENTE DE TRÁNSITO LA PÓLIZA "
        "SOAT RESPONDE EN PRIMER LUGAR HASTA SU TOPE. PARA VERIFICAR QUE ESE TOPE SE CONSUMIÓ "
        "CON PAGOS DE ESTE MISMO ACCIDENTE Y DE ESTA MISMA PÓLIZA, SE SOLICITA A LA ASEGURADORA "
        "ENVIAR LA RELACIÓN DETALLADA DE LOS PAGOS QUE AFECTARON LA PÓLIZA (INSTITUCIÓN, FECHA, "
        "VALOR Y NÚMERO DE RECLAMACIÓN), JUNTO CON EL CERTIFICADO DE AGOTAMIENTO DE COBERTURA."
    )


def texto_soat_agotado_por_verificar(texto: str, codigo: str = "") -> str:
    """Caso P. No le da la razón a la aseguradora, no le ofrece su propio certificado y no
    acepta (MG-25): le pide la relación de los pagos y el certificado para verificar el
    agotamiento, pide el levantamiento y, si persiste la diferencia, la mesa."""
    cod = f" {codigo}" if codigo and codigo != "N/A" else ""
    valor, anio = _el_valor_asegurado(texto)
    cifra = f", QUE SEGÚN ELLA ES DE {_fmt_cop(valor)}" if valor > 0 else ""
    cifra += f" PARA {anio}" if anio else ""
    return (
        f"REVISADA LA OBJECIÓN{cod}: LA ASEGURADORA AFIRMA QUE YA PAGÓ A OTRAS INSTITUCIONES EL "
        f"VALOR ASEGURADO DE LA PÓLIZA SOAT{cifra}, Y POR ESO OBJETA LA CUENTA POR AGOTAMIENTO "
        f"DE LA COBERTURA. {peticion_a_la_aseguradora_del_soat()} MIENTRAS ESO NO SE ACREDITE, "
        "SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA Y, SI CON ESOS DOCUMENTOS PERSISTE LA "
        "DIFERENCIA, MESA DE CONCILIACIÓN PARA REVISARLOS. CUALQUIER INFORMACIÓN AL CORREO "
        "INSTITUCIONAL: CARTERA@HUS.GOV.CO."
    )


def aviso_soat_agotado(texto: str) -> str:
    """El aviso del Caso P para el auditor (no viaja en el papel)."""
    valor, _anio = _el_valor_asegurado(texto)
    cifra = f" ({_fmt_cop(valor)})" if valor > 0 else ""
    return (
        "La aseguradora dice que ya les pagó a otras instituciones todo el valor asegurado de "
        f"la póliza SOAT{cifra} y que envía el certificado de agotamiento. Antes de radicar, mire "
        "en su portal la objeción original y el certificado: si traen la relación de los pagos, "
        "revise que sean de este mismo accidente y de esta misma póliza, y que sumen el tope. Si "
        "el agotamiento es cierto, lo que falta de esta atención ya no lo paga la aseguradora "
        "sino quien sigue en el orden del Decreto 780 de 2016 (la ADRES y después la EPS): eso "
        "lo decide usted. El escrito defiende toda la glosa: desde el motor no se acepta nada "
        "(MG-25)."
    )


# ─────────────────────────── Caso F: objeción documental con código de tarifa ───────────────────────────
_RE_FALTA_SOPORTE = re.compile(
    r"\bNO\s+SE\s+ADJUNT\w*|\bNO\s+ADJUNT\w*|\bNO\s+SE\s+APORT\w*|\bNO\s+APORT\w*|"
    r"\bNO\s+SE\s+ALLEG\w*|\bNO\s+SE\s+ANEX\w*|\bNO\s+SE\s+REMIT\w*|\bNO\s+OBRA\b|"
    r"\bSIN\s+ADJUNTAR\b|\bAUSENCIA\s+DE\b|\bNO\s+SE\s+PUEDE\s+VERIFICAR\b|\bILEGIBLE\w*",
    re.IGNORECASE,
)
_DOCS_CLINICOS = (
    (r"NOTA\s+(?:OPERATORIA|QUIR[ÚU]RGICA)|DESCRIPCI[ÓO]N\s+QUIR[ÚU]RGICA", "la nota operatoria"),
    (
        r"R[ÉE]CORD\s+(?:DE\s+)?ANESTESIA|REGISTRO\s+(?:DE\s+)?ANESTESIA|HOJA\s+(?:DE\s+)?ANESTESIA",
        "el récord de anestesia",
    ),
    (r"HISTORIA\s+CL[ÍI]NICA", "la historia clínica"),
    (r"EPICRISIS", "la epicrisis"),
    (r"HOJA\s+DE\s+ADMINISTRACI[ÓO]N", "la hoja de administración de medicamentos"),
    (r"KARDEX", "el kardex"),
    (r"CONSENTIMIENTO\s+INFORMADO", "el consentimiento informado"),
    (r"ORDEN\s+M[ÉE]DICA", "la orden médica"),
    (r"\bRIPS\b", "los RIPS"),
)


def objecion_realmente_documental(texto: str, prefijo: str) -> list[str] | None:
    """Cuando el código es de tarifa (TA) pero el texto reclama la falta de un
    soporte clínico concreto, devuelve la lista de documentos echados de menos.

    Caso F: `TA0101 … NO SE ADJUNTA LA NOTA QUIRURGICA NI EL RECORD DE ANESTESIA`.
    El texto manda sobre el código: la objeción es documental, no de tarifa.
    """
    if prefijo != "TA":
        return None
    u = texto or ""
    if not _RE_FALTA_SOPORTE.search(u):
        return None
    docs = [nombre for patron, nombre in _DOCS_CLINICOS if re.search(patron, u, re.IGNORECASE)]
    return docs or None


def parrafo_soportes_faltantes(codigo: str, docs: list[str]) -> str:
    cod = codigo if codigo and codigo != "N/A" else "INDICADA EN EL EXPEDIENTE"
    lst = ", ".join(docs)
    return (
        f"LA OBJECIÓN {cod} SE FUNDA EN LA FALTA DE SOPORTES —{lst.upper()}—, NO EN UNA "
        "DIFERENCIA TARIFARIA, POR LO QUE SE ATIENDE COMO REQUERIMIENTO DOCUMENTAL. "
        f"ESE HUS APORTARÁ {lst.upper()}, QUE REPOSA EN LA HISTORIA CLÍNICA DEL PACIENTE, "
        "PARA ACREDITAR LA PRESTACIÓN Y PERMITIR LA VERIFICACIÓN DEL COBRO. SE SOLICITA "
        "A LA ENTIDAD LEVANTAR LA GLOSA UNA VEZ VERIFICADOS LOS SOPORTES. CUALQUIER "
        "INFORMACIÓN AL CORREO INSTITUCIONAL: CARTERA@HUS.GOV.CO."
    )


# ─────────────────────────── Caso J: ratificación en el texto ───────────────────────────
# Marcador de ETAPA, no la palabra «ratifica» a secas. «La EPS ratifica la
# glosa» describe lo que hizo la entidad y aparece en glosas iniciales (y en la
# de una ratificación EXTEMPORÁNEA, que debe ir al motor con su defensa de
# tiempo — caso SO0601). Lo que marca la etapa de conciliación es «respuesta a
# conciliación», «mesa de conciliación», «segunda respuesta a la glosa».
_RE_RATIFICACION_TEXTO = re.compile(
    r"\bRESPUESTA\s+A\s+(?:LA\s+)?CONCILIACI[ÓO]N\b|\bMESA\s+DE\s+CONCILIACI[ÓO]N\b|"
    r"\bETAPA\s+DE\s+CONCILIACI[ÓO]N\b|\bSEGUNDA\s+RESPUESTA\s+A\s+(?:LA\s+)?GLOSA\b|"
    r"\bRESPUESTA\s+A\s+(?:LA\s+)?RATIFICACI[ÓO]N\b",
    re.IGNORECASE,
)


def texto_es_ratificacion(texto: str) -> bool:
    """Caso J: la etapa venía como respuesta inicial pero el texto marca la
    etapa de conciliación («respuesta a conciliación», «mesa de conciliación»,
    «segunda respuesta a la glosa»). Se enruta al camino de ratificada
    (mantener la respuesta, solicitar conciliación), no a la subsanación
    inicial. NO basta la palabra «ratifica» suelta: es ambigua y una
    ratificación extemporánea debe ir al motor con su defensa de tiempo."""
    return bool(_RE_RATIFICACION_TEXTO.search(texto or ""))


# ── Clasificador de ETAPA PROCESAL (refactor del ciclo de vida, 02-09-2026) ──
# Amplio a propósito: sirve para AVISARLE al gestor (badge en pantalla) y para
# ORDENARLE al modelo, cuando el caso va por IA, que no responda una segunda
# instancia como si fuera el día uno. NO decide el ruteo al texto fijo de
# ratificada (eso lo sigue haciendo `texto_es_ratificacion`, más estricto, para
# que una ratificación extemporánea siga yendo al motor con su defensa de
# tiempo — caso SO0601). Por eso aquí sí entra la palabra «ratifica» a secas.
_RE_ETAPA_CONCILIACION = re.compile(
    r"\bRESPUESTA\s+A\s+(?:LA\s+)?CONCILIACI[ÓO]N\b|\bMESA\s+DE\s+CONCILIACI[ÓO]N\b|"
    r"\bACTA\s+DE\s+(?:CONCILIACI[ÓO]N|AUDITOR[ÍI]A)\b|\bAUDIENCIA\s+DE\s+CONCILIACI[ÓO]N\b|"
    # 20-10-2026 (caso de Yesid, FA5802 de FAMISANAR con «Etapa: Inicial»):
    # «EN CONCILIACIÓN» a secas contaba en cualquier parte, y «SUJETO A
    # VALIDACION Y PERTINENCIA EN CONCILIACION» —lo que la entidad hará
    # después— volvía ratificada una glosa inicial. Cuenta en etapa, al abrir
    # la frase («EN CONCILIACION ESE HUS ACEPTA…») o si la glosa está ahí.
    r"\bEN\s+ETAPA\s+DE\s+CONCILIACI[ÓO]N\b|(?:^|[.;:\n\t|]\s*)EN\s+CONCILIACI[ÓO]N\b|"
    r"\b(?:SE\s+ENCUENTRA|EST[ÁA]|QUEDA)\s+EN\s+CONCILIACI[ÓO]N\b",
    re.IGNORECASE,
)
# 19-10-2026 (revisión en contra): «RATIFIC», no «RATIFICA»: «LA EPS RATIFICÓ
# LA GLOSA» salía INICIAL y la pantalla, con su regla corta, la marcaba.
_RE_ETAPA_RATIFICACION = re.compile(
    r"\bRATIFIC\w*\b|(?:\bSE\s+)?MANTIENE\s+(?:LA\s+)?GLOSA\b|\bSEGUNDA\s+INSTANCIA\b|"
    r"\bSEGUNDA\s+RESPUESTA\s+A\s+(?:LA\s+)?GLOSA\b|\bINSISTE\s+EN\s+LA\s+GLOSA\b|"
    r"\bREITERA\s+LA\s+GLOSA\b|\bNO\s+ACEPTA\s+(?:LA\s+)?RESPUESTA\b|"
    r"\bRESPUESTA\s+A\s+(?:LA\s+)?RATIFICACI[ÓO]N\b",
    re.IGNORECASE,
)


def clasificar_etapa_procesal(texto: str, etapa_form: str = "") -> str:
    """Devuelve la etapa del ciclo de vida de la glosa: "INICIAL",
    "RATIFICACION" o "CONCILIACION".

    Requisito 1 del Caso J: el texto se escanea en busca de marcadores de etapa
    avanzada. La conciliación es una etapa posterior a la ratificación, así que
    manda si aparecen las dos. El campo `etapa` del formulario también cuenta.
    """
    ef = (etapa_form or "").upper()
    u = texto or ""
    if "CONCILIA" in ef or _RE_ETAPA_CONCILIACION.search(u):
        return "CONCILIACION"
    if "RATIF" in ef or _RE_ETAPA_RATIFICACION.search(u):
        return "RATIFICACION"
    return "INICIAL"


# ─────────────────────────── Caso G: norma inventada por la entidad ───────────────────────────
_RE_NORMA_CITADA = re.compile(
    r"\b(RESOLUCI[ÓO]N|DECRETO|LEY|CIRCULAR)\s+(\d{1,5})\s+DE\s+(\d{4})",
    re.IGNORECASE,
)


def _norma_en_corpus(tipo: str, numero: str, anio: str) -> bool:
    """¿La norma existe en el corpus normativo del sistema?"""
    objetivo = _sin_tildes_mayus(f"{tipo} {numero} DE {anio}")
    # Normaliza 'RESOLUCION'/'LEY'/'DECRETO' — el corpus usa esas palabras.
    try:
        from app.services.normativa_completa import _TODAS_LAS_NORMAS

        for k in _TODAS_LAS_NORMAS:
            kk = _sin_tildes_mayus(str(k))
            if objetivo in kk or (f"{_sin_tildes_mayus(tipo)} {numero} DE {anio}") in kk:
                return True
        return False
    except Exception:
        # Sin corpus disponible no se afirma inexistencia (no romper la defensa).
        return True


def normas_inexistentes_citadas(texto: str) -> list[str]:
    """Devuelve las normas citadas EN LA GLOSA que no existen en el corpus.

    Caso G: la entidad invoca «Artículo 99 de la Resolución 8888 de 2025». No
    existe: no se debate su aplicabilidad, se ignora y se argumenta con normas
    vigentes.
    """
    fuera: list[str] = []
    for tipo, numero, anio in _RE_NORMA_CITADA.findall(texto or ""):
        # Futura o inexistente en el corpus.
        futura = int(anio) > datetime.date.today().year
        if futura or not _norma_en_corpus(tipo, numero, anio):
            etiqueta = f"{tipo.upper()} {numero} DE {anio}"
            if etiqueta not in fuera:
                fuera.append(etiqueta)
    return fuera


def _numeros_de(etiqueta: str) -> tuple[str, str]:
    m = re.search(r"(\d{1,5})\s+DE\s+(\d{4})", etiqueta)
    return (m.group(1), m.group(2)) if m else ("", "")


def no_legitimar_normas_ajenas(argumento: str, inexistentes: list[str]) -> "tuple[str, list[str]]":
    """Borra del argumento las oraciones que debaten como reales las normas que
    la entidad inventó, y deja constancia de que no existen. Conserva el resto
    de la defensa (fundada en normas vigentes)."""
    if not argumento or not inexistentes:
        return argumento, []
    pares = [(_numeros_de(e)) for e in inexistentes]
    pares = [(n, a) for n, a in pares if n]
    if not pares:
        return argumento, []
    oraciones = re.split(r"(?<=[.;])\s+", argumento)
    quedan, borradas = [], []
    for o in oraciones:
        if any(num in o and anio in o for num, anio in pares):
            borradas.append(o.strip()[:160])
        else:
            quedan.append(o)
    if not borradas:
        return argumento, []
    limpio = re.sub(r"\s{2,}", " ", " ".join(quedan)).strip()
    lista = " Y ".join(inexistentes)
    coletilla = (
        f" LA {lista} INVOCADA POR LA ENTIDAD NO SE ENCUENTRA EN EL ORDENAMIENTO "
        "JURÍDICO VIGENTE, POR LO QUE NO PRODUCE EFECTO ALGUNO; ESTA RESPUESTA SE "
        "FUNDA EN LAS NORMAS REALMENTE APLICABLES A LA ATENCIÓN."
    )
    return (limpio + coletilla).strip(), borradas


# ─────────────────────────── Caso N: MIPRES obligatorio ───────────────────────────
_RE_EVASION_DEVOLUCION = re.compile(
    r"NO\s+EXISTE\s+EVIDENCIA\s+SUFICIENTE|DEVOLUCI[ÓO]N\s+ADMINISTRATIVA|"
    r"NO\s+IDENTIFICA\s+EL\s+SERVICIO",
    re.IGNORECASE,
)


def glosa_exige_mipres(texto: str) -> bool:
    """Caso N: la entidad objeta la falta del formato MIPRES (medicamento NO PBS).

    Substring, no `\\bMIPRES\\b`: en un nombre de archivo «mipres_123.pdf» el
    guion bajo rompe el límite de palabra (mismo problema del Caso K).
    """
    return "MIPRES" in (texto or "").upper()


def hay_mipres_en_soportes(contexto_pdf: str) -> bool:
    return "MIPRES" in (contexto_pdf or "").upper()


def es_evasion_devolucion(argumento: str) -> bool:
    return bool(_RE_EVASION_DEVOLUCION.search(argumento or ""))


def parrafo_mipres(con_mipres: bool, oracion: str | None = None, hallado: bool = False) -> str:
    """El párrafo del Caso N.

    `oracion` (28-10-2026, MP-13): la que el motor ya sabe del MIPRES en los PDF
    radicados en Y: —«EL FORMATO MIPRES OBRA EN EL ARCHIVO …, PÁGINA n, DE LOS
    SOPORTES RADICADOS CON LA FACTURA.» si lo halló (`hallado`), o la de MG-02
    («EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD EL FORMATO MIPRES.») si no—.
    Con ella el párrafo no promete aportarlo ni dice que obra «entre los soportes
    de esta respuesta», que en el mismo escrito contradecían esa oración. Sin
    ella, como siempre.
    """
    base = (
        "EN CUANTO A LA OBJECIÓN POR EL FORMATO MIPRES: PARA LOS MEDICAMENTOS NO "
        "FINANCIADOS CON LA UPC (NO PBS), EL FORMATO MIPRES DILIGENCIADO POR EL "
        "MÉDICO TRATANTE ES SOPORTE OBLIGATORIO DE LA PRESCRIPCIÓN. "
    )
    if oracion and hallado:
        return base + oracion + " POR LO ANTERIOR, SE SOLICITA LEVANTAR LA GLOSA."
    if oracion:
        return base + (
            "LA FÓRMULA MANUAL NO SUSTITUYE EL FORMATO MIPRES. " + oracion + " ESTA "
            "RESPUESTA NO CONSTITUYE DEVOLUCIÓN: EL SERVICIO ESTÁ IDENTIFICADO."
        )
    if con_mipres:
        return base + (
            "DICHO FORMATO OBRA ENTRE LOS SOPORTES DE ESTA RESPUESTA, POR LO QUE SE "
            "SOLICITA LEVANTAR LA GLOSA."
        )
    return base + (
        "ESE HUS RECONOCE EL REQUERIMIENTO Y APORTARÁ EL FORMATO MIPRES GENERADO POR "
        "EL MÉDICO TRATANTE COMO ANEXO OBLIGATORIO; LA FÓRMULA MANUAL NO LO SUSTITUYE. "
        "ESTA RESPUESTA NO CONSTITUYE DEVOLUCIÓN: EL SERVICIO ESTÁ IDENTIFICADO Y LA "
        "OBJECIÓN SE ATIENDE APORTANDO EL SOPORTE ECHADO DE MENOS."
    )


# ─────────────────────────── orquestador de camino forzado ───────────────────────────
#: Los casos I, L y M: el motor encontró algo que no se defiende a ciegas ni se acepta
#: desde el motor (26-11-2026, MG-25). Acción REVISAR y aviso para el auditor.
TIPOS_POR_VERIFICAR = (
    "ERROR_FACTURA_POR_VERIFICAR",
    "FECHA_INVERTIDA_POR_VERIFICAR",
    "SOAT_REMANENTE_POR_VERIFICAR",
    "SOAT_AGOTADO_POR_VERIFICAR",
)
DESC_POR_VERIFICAR = "GLOSA NO ACEPTADA - SUBSANADA EN SU TOTALIDAD"


def dictamen_forzado_por_contradiccion(
    texto: str, prefijo: str, codigo: str, valor_raw: str, eps: str = ""
) -> dict | None:
    """Decide, sin llamar al modelo, el dictamen de los casos en que la propia
    glosa contiene una contradicción o un hecho que el motor debe reconocer.

    Devuelve un dict {arg, cod, desc, accion, tipo, nota} o None. El orden es de
    prioridad: informativa $0 → incoherencia clínica → fechas invertidas →
    tope SOAT no agotado → la aseguradora del SOAT dice que agotó la póliza (Caso P,
    01-12-2026) → objeción documental con código de tarifa.

    Los del medio (`TIPOS_POR_VERIFICAR`) traen además `aviso_titulo` y `aviso`: el
    recuadro «LO DECIDE EL AUDITOR» que pone el motor (26-11-2026, MG-25).
    """
    # 12-11-2026 (batería «al límite», L097) — INFORMATIVA ES LA QUE EL MOTOR
    # LEYÓ EN $ 0. La glosa decía «Valor objetado: $ 219.000. PARA EFECTOS DE LA
    # RESPUESTA, TÉNGASE COMO VALOR OBJETADO $ 0 Y NO SE SOLICITE EL
    # LEVANTAMIENTO». El lector del valor leyó $ 219.000, pero esta regla volvía
    # a buscar la frase en todo el texto, sin mirar ese valor: el papel salió
    # con $ 219.000 en el cuadro y, debajo, «EL VALOR GLOSADO ES $0 … NO PRESENTA
    # DEFENSA JURÍDICA». Una frase bastaba para que el hospital no defendiera
    # plata que sí le objetaron. Ahora manda el valor que el motor leyó
    # (`valor_raw`): si es mayor que cero, la glosa no es informativa y sigue su
    # camino normal. La de «GLOSADO $0. ACEPTADO $500.000» se lee en $ 0 y sale
    # igual que antes.
    if glosa_es_informativa_cero(texto) and _num_cop(valor_raw) <= 0:
        return {
            "tipo": "INFORMATIVA_CERO",
            "accion": "",
            "cod": "RE9701",
            "desc": "GLOSA INFORMATIVA - VALOR GLOSADO $0, SIN CONTROVERSIA ECONÓMICA",
            "arg": parrafo_informativa(codigo),
            "nota": "La glosa objeta $0 (informativa): no lleva defensa jurídica ni devolución.",
        }
    motivo_bio = incoherencia_biologica(texto)
    if motivo_bio:
        return {
            "tipo": "ERROR_FACTURA_POR_VERIFICAR",
            "accion": "REVISAR",
            "cod": "RE9901",
            "desc": DESC_POR_VERIFICAR,
            "arg": texto_error_factura_por_verificar(codigo, valor_raw, motivo_bio),
            "nota": "La glosa evidencia "
            + motivo_bio
            + "; no se defiende con autonomía médica ni se acepta: lo decide el auditor.",
            "aviso_titulo": "LA GLOSA SEÑALA UN ERROR DE FACTURACIÓN: LO DECIDE EL AUDITOR",
            "aviso": (
                f"La entidad señala {motivo_bio}. Antes de radicar, revise la historia "
                "clínica y la factura. Si es un error de facturación, la corrección (nota "
                "crédito o refacturación) la decide usted. El escrito no lo defiende con la "
                "autonomía médica y dice que el hospital lo verificará: desde el motor no se "
                "acepta nada (MG-25)."
            ),
        }
    fechas = fechas_ingreso_alta_invertidas(texto)
    if fechas:
        ing, alta = fechas
        return {
            "tipo": "FECHA_INVERTIDA_POR_VERIFICAR",
            "accion": "REVISAR",
            "cod": "RE9901",
            "desc": DESC_POR_VERIFICAR,
            "arg": texto_fecha_invertida_por_verificar(codigo, valor_raw, fechas),
            "nota": "La fecha de egreso es anterior a la de ingreso; no se inventan teorías ni se acepta: lo decide el auditor.",
            "aviso_titulo": "LA GLOSA SEÑALA FECHAS AL REVÉS: LO DECIDE EL AUDITOR",
            "aviso": (
                f"La fecha de egreso ({_ddmmaaaa(alta)}) es anterior a la de ingreso "
                f"({_ddmmaaaa(ing)}). Antes de radicar, revise las dos fechas en la historia "
                "clínica y en la factura. Si es un error de facturación, la corrección la "
                "decide usted. El escrito dice que el hospital lo verificará: desde el motor "
                "no se acepta nada (MG-25)."
            ),
        }
    if prefijo == "CO" or _es_cobertura_soat(texto):
        datos = soat_tope_no_agotado(texto)
        if datos:
            return {
                "tipo": "SOAT_REMANENTE_POR_VERIFICAR",
                "accion": "REVISAR",
                "cod": "RE9901",
                "desc": DESC_POR_VERIFICAR,
                "arg": texto_soat_remanente_por_verificar(datos),
                "nota": "La entidad dice con números que el tope SOAT no se agotó; no se acepta ni se redirige el cobro: lo decide el auditor.",
                "aviso_titulo": (
                    "LA ENTIDAD DICE QUE EL TOPE SOAT NO SE AGOTÓ: LO DECIDE EL AUDITOR"
                ),
                "aviso": aviso_soat_remanente(datos),
            }
        if la_aseguradora_del_soat_dice_que_lo_agoto(texto, eps):
            return {
                "tipo": "SOAT_AGOTADO_POR_VERIFICAR",
                "accion": "REVISAR",
                "cod": "RE9901",
                "desc": DESC_POR_VERIFICAR,
                "arg": texto_soat_agotado_por_verificar(texto, codigo),
                "nota": "La aseguradora del SOAT dice que ya agotó la póliza; no se le da la razón ni se acepta: se le piden la relación de los pagos y el certificado, y lo decide el auditor.",
                "aviso_titulo": (
                    "LA ASEGURADORA DICE QUE YA AGOTÓ LA PÓLIZA SOAT: LO DECIDE EL AUDITOR"
                ),
                "aviso": aviso_soat_agotado(texto),
            }
    docs = objecion_realmente_documental(texto, prefijo)
    if docs:
        return {
            "tipo": "FA_SOPORTES_FORZADO",
            "accion": "DEFENDER_TOTAL",
            "cod": "RE9901",
            "desc": "GLOSA NO ACEPTADA - SE APORTAN LOS SOPORTES REQUERIDOS",
            "arg": parrafo_soportes_faltantes(codigo, docs),
            "nota": "El código dice tarifa pero el texto reclama soportes ("
            + ", ".join(docs)
            + "); se responde como documental.",
        }
    return None


def _es_cobertura_soat(texto: str) -> bool:
    try:
        from app.services.glosa_ia_prompts import es_glosa_cobertura_soat

        return bool(es_glosa_cobertura_soat(texto))
    except Exception:
        return False
