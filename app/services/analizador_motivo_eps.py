"""Analizador del motivo de la EPS (R-cerebro mejora #6).

Antes de redactar el dictamen, extraemos del TEXTO DE LA GLOSA los
puntos concretos que la EPS está objetando, para que el LLM los
ataque uno por uno en el párrafo 2 (refutación fáctica).

Heurísticas (regex), nada de IA aquí — es pre-procesamiento barato
y determinístico. El bloque resultante se anexa al user_prompt.

Detecta:
  - motivo_principal: la frase clave del argumento de la EPS
  - valor_reconocido: $X que la EPS dice que sí paga
  - descuento_aplicado: descuento unilateral (-X%, UVB sustituto, etc.)
  - soportes_faltantes: documentos que la EPS dice que faltan
  - cups_alternativo: CUPS que la EPS PROPONE como sustituto
  - exige_devolucion: si pide reversar/devolver
  - normas_citadas_eps: leyes/decretos que cita la EPS
"""

from __future__ import annotations

import re

# ──────────────────────────────────────────────────────────────────────
# Patrones reutilizables
# ──────────────────────────────────────────────────────────────────────

# Valor reconocido por la EPS
# 14-10-2026 (batería b5dd0fd1, CON-04 y N06-B). En el formato de FAMISANAR,
# «SE RECONOCE LO AUTORIZADO; SE OBJETA DIFERENCIA DE $ 660300» mide justo los 40
# caracteres que se dejaban entre «SE RECONOCE» y la cifra, y el patrón se quedaba
# con lo OBJETADO: el prompt le decía a la IA «La EPS reconoce solo $660300»
# (N05 $4500, N06 $660300, N07 $307000), y N06-2 escribió que «EL VALOR
# RECONOCIDO POR LA EPS ES $660.300». El tramo ya no cruza el «;» ni una cifra
# que viene detrás de OBJET…, GLOS… o DIFERENCIA: sin cifra no se inventa ninguna.
_PAT_RECONOCE = re.compile(
    r"(?:SE\s+RECONOCE|RECONOCEMOS|SE\s+PAGA|RECONOCIDO)"
    r"(?:(?!OBJET|GLOS|DIFERENCIA|;)[^$]){0,40}?"
    r"\$\s*([\d.,]+)",
    re.IGNORECASE,
)

# Descuento unilateral
_PAT_DESCUENTO = re.compile(
    r"(SOAT\s*-?\s*\d{1,2}\s*%|"
    r"-\s*\d{1,2}\s*%|"
    r"DESCUENTO\s+DEL?\s+\d{1,2}\s*%|"
    r"TARIFA\s+UVB|"
    r"UVB\s+VIGENTE|"
    r"FACTOR\s+\d+\.\d+)",
    re.IGNORECASE,
)

# CUPS alternativo propuesto por la EPS (vs el facturado)
_PAT_CUPS_ALT = re.compile(
    r"(?:SE\s+RECONOCE|TARIFA\s+SOAT)[^.]{0,80}?"
    r"(?P<rotulo>C[ÓO]DIGO|CUPS)\s+(\d{4,7}[A-Z]?\d*)",
    re.IGNORECASE,
)
# 11-11-2026 (batería masiva; M057, M063, M072, M122, M124, M162 y M188). «SE
# RECONOCE LA TARIFA SOAT MENOS 10% SEGUN EL ACUERDO DE VOLUNTADES - CUPS 937001 -
# TERAPIA…»: el CUPS que va en su propia casilla del renglón, detrás de un guion,
# es el del servicio glosado, no uno que la entidad proponga. El motor le
# ordenaba a la IA refutar «el CUPS alternativo (937001)», que era el facturado, y
# los siete escritos salieron con «LA EPS PROPONE UN CUPS ALTERNATIVO».
_RE_VIENE_DE_OTRA_CASILLA = re.compile(r"\s[-–—]\s*$")

# Soportes que la EPS dice que faltan
# 13-10-2026 (batería 9c39ebc3, N12 con AU2302): la AUTORIZACIÓN no va aquí. El
# punto «faltan» manda refutar con la historia clínica y la norma de RIPS, y una
# autorización no se refuta así: lo de la autorización lo contesta el módulo AU.
_PAT_SOPORTES_FALT = re.compile(
    r"(?:FALTA|NO\s+(?:SE\s+)?(?:ANEX[OAÓ]|APORT[AÓO]|REMITI[ÓO])|"
    r"SIN|AUSENCIA\s+DE)\s+"
    r"(HISTORIA\s+CL[ÍI]NICA|EPICRISIS|RIPS|"
    r"ORDEN\s+M[ÉE]DICA|"
    r"F[ÓO]RMULA(?:\s+M[ÉE]DICA)?|"
    r"REPORTE\s+(?:DE\s+)?(?:LABORATORIO|RADIOLOG[ÍI]A|PATOLOG[ÍI]A)|"
    r"NOTA\s+M[ÉE]DICA|EVOLUCI[ÓO]N|"
    r"REGISTRO\s+(?:DE\s+)?(?:PROCEDIMIENTO|CIRUG[ÍI]A)|"
    r"FIRMA\s+M[ÉE]DICA|"
    r"SOPORTE[S]?(?:\s+\w+)?|"
    r"DOCUMENTO[S]?(?:\s+\w+)?)",
    re.IGNORECASE,
)

# Pedido de devolución/reverso
_PAT_DEVOLUCION = re.compile(
    r"(?:DEVOLUCI[ÓO]N|REVERS[AO]R?|RECUPERAR|REINTEGRO|"
    r"DEVOLVER\s+EL?\s+VALOR)",
    re.IGNORECASE,
)

# Normas citadas por la EPS
# Ronda 21 (caso MEDIMÁS): ampliado para capturar abreviaturas (Res., Dto.,
# Dec.), año con slash (Decreto 4747/2007) y sufijo de artículo contiguo
# (Art. 20). Antes "Res. 0112/2012" y "Decreto 4747/2007 Art. 20" no se
# extraían y nunca llegaban al bloque de puntos a refutar del prompt.
_PAT_NORMA = re.compile(
    r"\b(LEY\s+\d+(?:\s*(?:DE|/)\s*\d{4})?(?:\s+ART\.?\s*\d+)?|"
    r"(?:RESOLUCI[ÓO]N|RES\.)\s+\d+(?:\s*[/\s]\s*\d{4})?(?:\s+ART\.?\s*\d+)?|"
    r"(?:DECRETO|DTO\.|DEC\.)\s+\d+(?:\s*(?:DE|/)\s*\d{4})?(?:\s+ART\.?\s*\d+)?|"
    r"CIRCULAR\s+\d+(?:[/\s]\d{4})?)",
    re.IGNORECASE,
)

# Frases de pertinencia (criterio médico cuestionado)
_PAT_PERTINENCIA = re.compile(
    r"(NO\s+(?:ES\s+)?PERTINENTE|FALTA\s+JUSTIFICACI[ÓO]N\s+CL[ÍI]NICA|"
    r"NO\s+SE\s+JUSTIFICA|CRITERIO\s+M[ÉE]DICO|"
    r"AUDITOR[ÍI]A\s+CL[ÍI]NICA|REVISI[ÓO]N\s+CL[ÍI]NICA)",
    re.IGNORECASE,
)


# ── Dos causales que se le escapaban (24-08-2026) ─────────────────────
#
# La auditoría encontró tres dictámenes que contestaron algo distinto de lo
# que la EPS levantó:
#
#   · GL-194 y GL-202 — la EPS glosó «precio superior al regulado» de un
#     medicamento (Abiraterona) y el dictamen respondió sobre la validez
#     formal de la factura electrónica y sobre la tarifa SOAT del contrato,
#     sin tocar la regulación de precios ni una vez.
#   · GL-190 — la EPS pidió «se reliquida a manual ISS 2001» y el dictamen
#     nunca dice por qué el ISS 2001 no aplica: solo reafirma que rige SOAT.
#
# Ninguna de las dos causales tenía patrón, así que el bloque que le dice al
# motor qué atacar salía vacío y la respuesta se iba por lo genérico.
_PAT_PRECIO_REGULADO = re.compile(
    r"(PRECIO\s+(?:SUPERIOR|POR\s+ENCIMA)\s+(?:AL?\s+)?(?:PRECIO\s+)?REGULADO|"
    r"PRECIO\s+M[ÁA]XIMO\s+DE\s+VENTA|CONTROL\s+DIRECTO\s+DE\s+PRECIOS|"
    r"MEDICAMENTO\s+REGULADO|CNPMDM|CIRCULAR\s+19\s+DE\s+2024|"
    r"SOBRECOSTO\s+(?:DE|EN)\s+MEDICAMENTO)",
    re.IGNORECASE,
)
_PAT_MANUAL_ALTERNO = re.compile(
    r"(RELIQUID\w*\s+(?:A|SEG[ÚU]N|CON)\s+(?:EL\s+)?MANUAL|"
    r"MANUAL\s+ISS\s*2001|\bISS\s*2001\b|"
    r"SE\s+LIQUIDA\s+(?:A|SEG[ÚU]N)\s+(?:EL\s+)?MANUAL)",
    re.IGNORECASE,
)


# ──────────────────────────────────────────────────────────────────────
# API pública
# ──────────────────────────────────────────────────────────────────────


def extraer_puntos_eps(texto_glosa: str) -> dict:
    """Extrae los puntos clave del motivo de la EPS.

    Retorna dict con campos siempre presentes (None / [] si no aplica):
      motivo_principal, valor_reconocido, descuento_aplicado,
      cups_alternativo, soportes_faltantes, exige_devolucion,
      normas_citadas_eps, cuestiona_pertinencia
    """
    texto = (texto_glosa or "").strip()
    if not texto:
        return _vacio()

    # Tomamos las primeras 800 chars como "motivo principal"
    motivo_principal = re.sub(r"\s+", " ", texto[:800]).strip() if texto else None

    # Valor reconocido
    valor_reconocido = None
    m = _PAT_RECONOCE.search(texto)
    if m:
        valor_reconocido = "$" + m.group(1).strip().rstrip(".,")

    # Descuento aplicado
    # 14-10-2026 (batería b5dd0fd1, R-04 de la revisión en contra): todas las
    # coincidencias, no solo la primera. En «SE LIQUIDA A TARIFA UVB CON DESCUENTO
    # DEL 20%» la primera es «TARIFA UVB», y con ella el −20 % quedaba escondido:
    # el prompt lo daba como lo que pacta el contrato de FAMISANAR (−5 %). El punto
    # que se le muestra a la IA es el primero que trae un número (porcentaje o
    # factor); la UVB sola, si no hay otro. `descuentos_citados` los trae todos,
    # para compararlos con el contrato (`es_el_descuento_del_contrato`).
    descuentos_citados: list[str] = []
    for m in _PAT_DESCUENTO.finditer(texto):
        d = re.sub(r"\s+", " ", m.group(1).strip().upper())
        if d not in descuentos_citados:
            descuentos_citados.append(d)
    descuento_aplicado = next(
        (d for d in descuentos_citados if re.search(r"\d", d)),
        descuentos_citados[0] if descuentos_citados else None,
    )

    # CUPS alternativo
    # 09-10-2026 (batería 71cab92a, N22 y N25): «SE RECONOCE TARIFA SOAT… -
    # CUPS 871121 - RADIOGRAFIA… - Valor objetado» es el renglón glosado, no un
    # CUPS que la EPS proponga. Si el capturado es el código de un renglón del
    # concepto, no hay alternativo y no se le pide a la IA refutar algo que la
    # entidad no dijo.
    cups_alternativo = None
    m = _PAT_CUPS_ALT.search(texto)
    if m:
        cups_alternativo = m.group(2).strip()
        from app.utils.parsers_glosa import _servicio_del_renglon_del_concepto

        renglon = _servicio_del_renglon_del_concepto(texto, cups_alternativo)
        if renglon and renglon[0].upper() == cups_alternativo.upper():
            cups_alternativo = None
        elif _RE_VIENE_DE_OTRA_CASILLA.search(texto[: m.start("rotulo")]):
            cups_alternativo = None  # la casilla «- CUPS x -» del renglón (11-11-2026)

    # Soportes faltantes (todos los matches)
    soportes_faltantes = []
    for m in _PAT_SOPORTES_FALT.finditer(texto):
        item = m.group(1).strip().upper()
        # Normaliza espacios múltiples
        item = re.sub(r"\s+", " ", item)
        if item not in soportes_faltantes:
            soportes_faltantes.append(item)
        if len(soportes_faltantes) >= 6:
            break

    # Exige devolución
    exige_devolucion = bool(_PAT_DEVOLUCION.search(texto))

    # Normas citadas por la EPS
    normas_citadas_eps = []
    for m in _PAT_NORMA.finditer(texto):
        norma = re.sub(r"\s+", " ", m.group(1).strip()).upper()
        if norma not in normas_citadas_eps:
            normas_citadas_eps.append(norma)
        if len(normas_citadas_eps) >= 5:
            break

    # Pertinencia clínica
    cuestiona_pertinencia = bool(_PAT_PERTINENCIA.search(texto))

    # Lo cobrado y lo pactado que escribe la propia entidad, cuando su glosa de
    # «mayor valor» se contradice (MG-13 pieza 3a, 26-10-2026, GL-6763).
    from app.utils.parsers_glosa import cobrado_y_pactado_de_la_glosa

    _cifras = cobrado_y_pactado_de_la_glosa(texto)

    return {
        "precio_regulado": bool(_PAT_PRECIO_REGULADO.search(texto)),
        "manual_alterno": (
            _PAT_MANUAL_ALTERNO.search(texto).group(1).strip().upper()
            if _PAT_MANUAL_ALTERNO.search(texto)
            else None
        ),
        "motivo_principal": motivo_principal,
        "valor_reconocido": valor_reconocido,
        "descuento_aplicado": descuento_aplicado,
        "descuentos_citados": descuentos_citados,
        "cups_alternativo": cups_alternativo,
        "soportes_faltantes": soportes_faltantes,
        "exige_devolucion": exige_devolucion,
        "normas_citadas_eps": normas_citadas_eps,
        "cuestiona_pertinencia": cuestiona_pertinencia,
        "cifras_de_la_entidad": _cifras if _cifras and _cifras["se_contradice"] else None,
    }


def _vacio() -> dict:
    return {
        "precio_regulado": False,
        "manual_alterno": None,
        "motivo_principal": None,
        "valor_reconocido": None,
        "descuento_aplicado": None,
        "descuentos_citados": [],
        "cups_alternativo": None,
        "soportes_faltantes": [],
        "exige_devolucion": False,
        "normas_citadas_eps": [],
        "cuestiona_pertinencia": False,
        "cifras_de_la_entidad": None,
    }


def porcentaje_pactado(contrato: dict | None) -> int | None:
    """El descuento que pacta el contrato, en puntos enteros (factor 0,95 → 5), o None.

    14-10-2026 (batería b5dd0fd1, R-10 de la revisión en contra): una sola cuenta
    para el bloque de los puntos de la EPS, el cálculo de ejemplo del prompt y el
    freno de la ficha (`glosa_service._llama_indebido_el_descuento_pactado`). Del
    factor de la ficha; sin factor, del «-X %» de la tarifa pactada.
    """
    if not isinstance(contrato, dict):
        return None
    try:
        factor = float(contrato.get("factor") or 0)
    except (TypeError, ValueError):
        factor = 0.0
    if 0 < factor < 1:
        return int(round((1 - factor) * 100))
    m = re.search(r"-\s*(\d{1,2})\s*%", str(contrato.get("tarifa") or ""))
    return int(m.group(1)) if m else None


def es_el_descuento_del_contrato(
    descuento: str | list[str] | tuple[str, ...] | None, contrato: dict | None
) -> bool:
    """¿El «-X %» (o la UVB) que cita la glosa es lo que pacta el propio contrato?

    14-10-2026 (batería b5dd0fd1, CON-03 y N06-A). `contrato` es la ficha del
    BLOQUE 1 (`glosa_ia_prompts.get_contrato`), y quien llama la pasa solo si
    el contrato rige y la causal es de tarifa o de contrato. Con FAMISANAR
    (factor 0,95, «SOAT UVB VIGENTE -5 %») la glosa dice «EQUIVALENTE A TARIFA
    SOAT_UVB-2026 + -5%»: ese −5 % es el del contrato.

    `descuento` puede ser uno solo o todos los que cita la glosa
    (`extraer_puntos_eps()["descuentos_citados"]`; R-04, 14-10-2026). Si la glosa
    trae algún porcentaje o factor, todos tienen que ser el del contrato: en
    «TARIFA UVB CON DESCUENTO DEL 20%» el −20 % no es lo pactado aunque la UVB sí
    lo sea. «TARIFA UVB» o «UVB VIGENTE» cuentan como lo pactado solo si la
    glosa no trae otro porcentaje.
    """
    if not descuento or not isinstance(contrato, dict):
        return False
    citados = [descuento] if isinstance(descuento, str) else list(descuento)
    citados = [str(c).upper() for c in citados if c]
    if not citados:
        return False
    tarifa = str(contrato.get("tarifa") or "").upper()
    try:
        factor = float(contrato.get("factor") or 0)
    except (TypeError, ValueError):
        factor = 0.0
    pactado = porcentaje_pactado(contrato)
    con_numero: list[bool] = []
    for desc in citados:
        m = re.search(r"FACTOR\s+(\d+\.\d+)", desc)
        if m:
            con_numero.append(0 < factor < 1 and abs(float(m.group(1)) - factor) < 0.0005)
            continue
        m = re.search(r"(\d{1,2})\s*%", desc)
        if m:
            con_numero.append(pactado is not None and int(m.group(1)) == pactado)
    if con_numero:
        return all(con_numero)
    # «TARIFA UVB», «UVB VIGENTE»: la UVB es la base del contrato que la pacta.
    return any("UVB" in desc for desc in citados) and "UVB" in tarifa


def bloque_puntos_a_refutar(
    puntos: dict,
    parrafo_frente: bool = False,
    contrato_que_rige: dict | None = None,
    documento_que_precisa: str = "",
) -> str:
    """Construye el bloque a anexar al user_prompt para que el LLM
    sepa qué debe atacar punto por punto.

    Solo emite el bloque si hay AL MENOS UN punto detectado.

    `parrafo_frente` (13-10-2026, batería 9c39ebc3): la respuesta lleva
    plantilla del banco HUS y su bloque pide el párrafo «FRENTE A LA GLOSA…»
    antes del cierre (`few_shot_gold.pide_el_parrafo_frente_a_la_glosa`). La
    plantilla es de un solo párrafo: pedir un «párrafo 2» contradecía la
    regla de copiarla, y lo que la EPS objeta va en ese párrafo.

    `contrato_que_rige` (14-10-2026, batería b5dd0fd1): la ficha del BLOQUE 1,
    solo cuando el contrato rige y la causal es de tarifa o de contrato (ver
    `es_el_descuento_del_contrato`).

    `documento_que_precisa` (14-10-2026, batería b5dd0fd1): el documento que la
    glosa ya nombra (`lo_que_pide_la_entidad.documento_que_ya_preciso`), el mismo
    que reciben el system prompt y el aviso de expediente.
    """
    donde = (
        "Con la plantilla del banco HUS no hay «párrafo 2»: el párrafo corto «FRENTE A LA "
        "GLOSA…» justo antes del cierre"
        if parrafo_frente
        else "Tu párrafo 2"
    )
    if not puntos:
        return ""
    # 14-10-2026 (batería b5dd0fd1, CON-03 y N06-A). Con FAMISANAR el «-5%» de la
    # glosa es el factor del contrato que el BLOQUE 1 da como pactado, y este
    # bloque le mandaba a la IA refutarlo como descuento unilateral con los arts.
    # 871 y 1602: las tres vueltas de N06 escribieron «UN DESCUENTO UNILATERAL
    # DEL -5% SIN FUNDAMENTO CONTRACTUAL». Ese descuento ya no es un punto que se
    # refuta: va como nota, sin decir dónde está la diferencia (la base, el código
    # o la cantidad), que eso lo dicen los datos.
    _desc_pactado = es_el_descuento_del_contrato(
        puntos.get("descuentos_citados") or puntos.get("descuento_aplicado"), contrato_que_rige
    )
    _sin_leer = bool((contrato_que_rige or {}).get("_texto_no_leido"))
    nota_descuento = (
        f"⚠ El «{puntos['descuento_aplicado']}» que cita la glosa es lo que pacta el "
        "contrato del BLOQUE 1 "
        f"(«{str((contrato_que_rige or {}).get('tarifa') or '').strip()}»): no lo llames "
        "descuento unilateral ni no pactado. Si la cifra que reconoce la entidad no cuadra "
        "con lo pactado, discute la base o el código sobre el que se aplicó, con los datos "
        "del BLOQUE 1."
        if _desc_pactado
        else ""
    )
    tiene_algo = any(
        [
            puntos.get("cifras_de_la_entidad"),
            puntos.get("valor_reconocido"),
            puntos.get("descuento_aplicado") and not _desc_pactado,
            puntos.get("cups_alternativo"),
            puntos.get("soportes_faltantes"),
            puntos.get("exige_devolucion"),
            puntos.get("cuestiona_pertinencia"),
            puntos.get("precio_regulado"),
            puntos.get("manual_alterno"),
        ]
    )
    if not tiene_algo:
        # SIN PUNTOS RECONOCIDOS, IGUAL SE LE PONE LA CAUSAL DELANTE
        # (24-08-2026). Antes, si ninguno de los patrones enganchaba, este
        # bloque desaparecía entero y el motor se quedaba sin nadie que le
        # dijera QUÉ tenía que refutar. Ahí es donde se colaban los dictámenes
        # que contestan otra cosa: la EPS glosaba «precio superior al
        # regulado» y la respuesta hablaba de la validez formal de la factura.
        # Los patrones no pueden cubrir todas las formas de escribir una
        # objeción, pero el texto literal de la EPS siempre está: se le pone
        # delante y se le exige contestar ESO.
        motivo = (puntos.get("motivo_principal") or "").strip()
        if not motivo:
            return ""
        return "\n".join(
            [
                "",
                "═══ LO QUE LA EPS OBJETA (texto literal de la glosa) ═══",
                f"  «{motivo[:400]}»",
                "",
                f"{donde} DEBE contestar ESA afirmación, no otra. Si respondes",
                "sobre un tema distinto —aunque sea correcto— la EPS ratifica la",
                "glosa: lo que no se contesta se da por aceptado.",
            ]
            + ([nota_descuento] if nota_descuento else [])
            + [""]
        )

    partes = [
        "",
        "═══ PUNTOS DE LA EPS A REFUTAR (auto-extraídos del texto de la glosa) ═══",
        f"{donde} DEBE atacar UNO POR UNO los siguientes puntos:",
    ]
    if parrafo_frente:
        # Ese párrafo no cita normas: las de los puntos de abajo van solo si
        # ya están en la plantilla.
        partes.append(
            "Las normas que se nombran abajo van solo si ya están en la plantilla: ese "
            "párrafo no cita normas nuevas."
        )
    partes.append("")
    n = 1
    _cif = puntos.get("cifras_de_la_entidad")
    if _cif:
        # MG-13 pieza 3a (26-10-2026, GL-6763): la propia glosa de «mayor valor»
        # dice que lo cobrado no supera lo pactado. Es lo más fuerte del caso.
        from app.utils.parsers_glosa import _pesos

        _como = "es MENOR que" if _cif["relacion"] == "MENOR" else "es IGUAL a"
        partes.append(
            f"  {n}. ESTE ES EL ARGUMENTO PRINCIPAL. La propia entidad escribe que se "
            f"cobró {_pesos(_cif['cobrado'])} y que lo pactado es {_pesos(_cif['pactado'])}: "
            f"lo cobrado {_como} lo pactado, así que NO HAY MAYOR VALOR COBRADO y la glosa "
            "se contradice sola. Cita las dos cifras como palabras de la entidad («según "
            "la propia glosa»), sin cláusulas ni porcentajes del contrato."
        )
        n += 1
    if puntos.get("valor_reconocido"):
        partes.append(
            f"  {n}. La EPS reconoce solo {puntos['valor_reconocido']} — "
            "argumenta que la liquidación correcta corresponde al "
            "VALOR FACTURADO según el contrato/manual aplicable."
        )
        n += 1
    if puntos.get("descuento_aplicado") and not _desc_pactado and _sin_leer:
        # MG-13 pieza 3a (26-10-2026): el contrato lo confirmó coordinación pero
        # no se ha leído: no se sabe si ese descuento es el pactado.
        partes.append(
            f"  {n}. La EPS aplica un descuento («{puntos['descuento_aplicado']}»). Exígele "
            "que señale en qué parte del contrato suscrito se apoya, sin afirmar que es o "
            "que no es el pactado: el motor todavía no ha leído ese contrato."
        )
        n += 1
    elif puntos.get("descuento_aplicado") and not _desc_pactado:
        partes.append(
            f"  {n}. La EPS aplica un descuento unilateral "
            f'("{puntos["descuento_aplicado"]}") — invoca Art. 871 '
            "C.Comercio (buena fe) y Art. 1602 C.Civil (contrato es ley "
            "entre partes) para sostener que NO es admisible modificar "
            "tarifa pactada en vía de glosa."
        )
        n += 1
    if puntos.get("cups_alternativo"):
        partes.append(
            f"  {n}. La EPS propone CUPS alternativo "
            f"({puntos['cups_alternativo']}) — sostén que el CUPS "
            "facturado por HUS es el que CORRESPONDE al servicio "
            "prestado; el alternativo no refleja la complejidad real. "
            "No afirmes que algo consta en un documento que no tienes."
        )
        n += 1
    if puntos.get("soportes_faltantes"):
        soportes = ", ".join(puntos["soportes_faltantes"][:3])
        # 13-10-2026 (batería 9c39ebc3, N08 y N13): sin el documento a la vista,
        # «refuta con la historia clínica» se volvía «LOS CUALES SE ENCUENTRAN EN
        # EL EXPEDIENTE». La salida aprobada el 30-09: ofrecerlo y exigir que la
        # entidad precise cuál echa de menos. Y la historia clínica no es «plena
        # prueba» (regla 8.quaterdecies d): es prueba documental idónea.
        # Revisión en contra del 13-10: si la EPS ya nombró el documento (no
        # solo «soportes» o «documentos»), se ofrece por su nombre, como dice el
        # system prompt del mismo caso; pedirle que precise contradecía al prompt.
        _nombrados = [
            doc
            for doc in puntos["soportes_faltantes"]
            if not re.match(r"(?:SOPORTE|DOCUMENTO)", doc)
        ]
        _ofrecer = "ofrécelo y exige a la entidad que precise cuál echa de menos. "
        # 14-10-2026 (batería b5dd0fd1, SM-05 y N08-C): «ofrécelo por su nombre»
        # salía copiado en el escrito («PUEDEN SER PROPORCIONADOS DE INMEDIATO POR
        # NOMBRE», N08-2). Ahora la oración que lo ofrece, con el documento que
        # precisó la entidad: el mismo de todo el prompt (`documento_que_precisa`),
        # no el pedazo que lee este analizador («faltan: ORDEN MEDICA» cuando el
        # resto del prompt decía «ORDEN MEDICA Y RESULTADO DEL HEMOGRAMA»).
        if documento_que_precisa or _nombrados:
            from app.services.glosa_ia_prompts import ofrecelo_con_la_oracion

            _doc = documento_que_precisa or " Y ".join(_nombrados[:3])
            soportes = documento_que_precisa or soportes
            _ofrecer = (
                "la entidad ya dijo cuál echa de menos, no le pidas precisarlo; "
                + ofrecelo_con_la_oracion(_doc)
                + ". "
            )
        partes.append(
            f"  {n}. La EPS dice que faltan: {soportes} — si no tienes ese "
            "documento a la vista, no digas que está en el expediente: "
            + _ofrecer
            # 14-10-2026 (batería b5dd0fd1, H14): la calificación es del
            # hospital, no de la resolución (su art. 1 solo define la historia).
            + "Fundamento: la historia clínica, que la Resolución 1995/1999 define "
            "(documento privado, obligatorio y sometido a reserva) y que es, para el "
            "hospital, la prueba documental idónea, y la norma de RIPS vigente al momento "
            # 28-10-2026: sin «y Circular 030/2013 si son errores formales
            # subsanables»: esa circular es de aclaración de cartera.
            "de la prestación (Res. 948/2026; Res. 2275/2023 si el servicio "
            "es anterior al 14-05-2026)."
        )
        n += 1
    if puntos.get("cuestiona_pertinencia"):
        partes.append(
            f"  {n}. La EPS cuestiona pertinencia clínica — invoca "
            "Art. 17 Ley 1751/2015 (autonomía médica). "
            "Recalca que el médico tratante es el competente para "
            "valorar; auditoría administrativa NO sustituye criterio "
            "clínico."
        )
        n += 1
    if puntos.get("precio_regulado"):
        partes.append(
            f"  {n}. La EPS dice que el precio supera el REGULADO — este es el "
            "punto a atacar, no la validez de la factura ni la tarifa del "
            "contrato. Responde sobre la regulación de precios: la Circular 19 "
            "de 2024 del CNPMDM fija el precio máximo por MERCADO RELEVANTE "
            "(mg/unidad), y su Parágrafo 2 del Art. 1 permite a la IPS "
            "ADICIONAR el margen del Art. 11 de la Circular 18 de 2024. Exige "
            "que la EPS indique el CUM, el mercado relevante y el precio máximo "
            "concreto con que hizo la comparación."
        )
        n += 1
    if puntos.get("manual_alterno"):
        partes.append(
            f"  {n}. La EPS pide reliquidar con otro manual "
            f'("{puntos["manual_alterno"]}") — NO basta con reafirmar cuál rige. '
            "Di EXPRESAMENTE por qué ese manual NO aplica a este contrato y a "
            "este servicio: qué manual quedó pactado, en qué cláusula, y desde "
            "cuándo. Sin esa explicación la EPS ratifica."
        )
        n += 1
    if puntos.get("exige_devolucion"):
        partes.append(
            f"  {n}. La EPS exige devolución/recuperación — sostén que "
            "el servicio fue efectivamente prestado y documentado "
            "(Art. 177 Ley 100/1993 obliga al pago)."
        )
        n += 1

    if puntos.get("normas_citadas_eps"):
        partes.append("")
        partes.append(
            "Normas que cita la EPS (puedes contrastarlas o aceptarlas "
            "según convenga): " + ", ".join(puntos["normas_citadas_eps"])
        )

    if nota_descuento:
        partes.append("")
        partes.append(nota_descuento)
    partes.append("")
    # 13-10-2026 (batería 9c39ebc3, N12): sin pedir «EN PRIMER LUGAR / EN SEGUNDO
    # LUGAR…», que el bloque de complejidad baja prohíbe en el mismo prompt.
    partes.append(
        "⚠ Si dejas algún punto SIN refutar, la EPS lo usará para ratificar. "
        + (
            "Cada punto se contesta en ese párrafo."
            if parrafo_frente
            else "Cada punto = una razón en P2."
        )
    )
    partes.append("═══════════════════════════════════════════════════════════")
    partes.append("")
    return "\n".join(partes)


def construir_bloque_motivo_eps(
    texto_glosa: str,
    parrafo_frente: bool = False,
    contrato_que_rige: dict | None = None,
    documento_que_precisa: str = "",
) -> str:
    """Helper de un solo paso: parsea y formatea (`parrafo_frente`,
    `contrato_que_rige` y `documento_que_precisa`: ver `bloque_puntos_a_refutar`)."""
    try:
        puntos = extraer_puntos_eps(texto_glosa)
        return bloque_puntos_a_refutar(
            puntos,
            parrafo_frente=parrafo_frente,
            contrato_que_rige=contrato_que_rige,
            documento_que_precisa=documento_que_precisa,
        )
    except Exception:
        return ""
