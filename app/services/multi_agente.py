"""Arquitectura multi-agente para dictámenes jurídicos premium.

Ronda 6 de la visión premium. En lugar de UN prompt genérico, dividimos
la tarea en agentes especializados que colaboran:

  - Agente JURÍDICO: cita normas, artículos, jurisprudencia correcta
  - Agente CLÍNICO: valida pertinencia médica, interpreta HC y CUPS
  - Agente TARIFARIO: calcula UVB/SMDLV/factor SOAT con precisión
  - Agente CONCILIADOR: ajusta tono, estructura, cierres formales

Un ORQUESTADOR combina las salidas en un único dictamen coherente.

Diseño sobrio: NO duplicamos llamadas a IA por cada agente (eso sería
4x el costo). Los "agentes" son funciones Python deterministas que
enriquecen el PROMPT antes de UNA sola llamada al LLM. El LLM recibe
el prompt aumentado con todos los insumos de los agentes.

Beneficios:
  - Mejor calidad sin multiplicar costo
  - Cada agente evoluciona independientemente
  - Debugging más fácil: si falla la cita normativa, revisas SOLO el
    agente jurídico
  - Caché IA se mantiene efectivo (mismo flujo = mismo hash)
"""

from __future__ import annotations

import re


# ─── Agente Jurídico ────────────────────────────────────────────────────────


def agente_juridico(
    codigo_glosa: str,
    eps: str,
    etapa: str,
    texto_glosa: str | None = None,
    fecha_hecho=None,
    anio_del_servicio: int | None = None,
) -> dict:
    """Devuelve citas normativas especializadas según tipo de glosa + contexto.

    Output: dict con:
      - normas_primarias: lista de citas CLAVE que la IA DEBE usar
      - normas_secundarias: refuerzos opcionales
      - jurisprudencia: sentencias relevantes
      - evitar: citas prohibidas para este caso (ej. NO T-760 en FF.MM.)
      - marco: normas que se NOMBRAN por su materia, sin atribuirles contenido
        (14-10-2026, batería b5dd0fd1, H03 y CON-05)

    `anio_del_servicio` es el año de la primera atención del RIPS, el único que
    lo prueba (14-10-2026, L01): con él se escoge el plan de beneficios.
    """
    prefijo = (codigo_glosa or "")[:2].upper()
    eps_up = (eps or "").upper()
    es_ratif = "RATIF" in (etapa or "").upper()
    # 30-09-2026 (caso 5 de la prueba del auditor, POSITIVA): a una ARL este
    # bloque le ordenaba «citar explícitamente» el plan de beneficios, lo
    # contrario de la regla ARL del prompt, y la IA contestó con el plan de
    # beneficios. Misma política que el router desde el 05-08: a una ARL no
    # se le sirve el régimen de salud. Se decide igual que el bloque de
    # régimen del prompt: un Dispensario o el FOMAG siguen con su régimen
    # aunque el texto hable de accidente de trabajo.
    from app.services.glosa_ia_prompts import regimen_es_arl, regimen_propio

    es_arl = regimen_es_arl(eps, texto_glosa, fecha_hecho=fecha_hecho)
    # 30-09-2026 (batería de prueba, B07, B08 y B32): el régimen propio del
    # pagador, decidido igual que el bloque de régimen del prompt.
    regimen = "" if es_arl else regimen_propio(eps, texto_glosa, fecha_hecho=fecha_hecho)
    es_magisterio = not es_arl and ("MAGISTERIO" in regimen or "FOMAG" in eps_up)
    es_ppl = not es_arl and ("PRIVADA DE LA LIBERTAD" in regimen or "PPL" in eps_up)
    es_ffmm_o_policia = (
        not es_arl
        and not es_magisterio
        and not es_ppl
        and (
            bool(regimen)
            or any(k in eps_up for k in ("FUERZAS", "POLICIA", "SANIDAD", "DISPENSARIO"))
        )
    )
    con_regimen_propio = es_magisterio or es_ppl or es_ffmm_o_policia

    resultado = {
        "normas_primarias": [],
        "normas_secundarias": [],
        "jurisprudencia": [],
        "evitar": [],
        "marco": [],
    }

    # Base común para toda glosa: el Manual Único.
    # 13-10-2026 (batería 9c39ebc3, BA-01 y CIT-10): aquí iba también «Ley
    # 1438/2011 Art. 56 y 57 (plazos EPS/IPS para glosas y conciliación)» en
    # TODA glosa, y la IA lo copiaba: «ARTÍCULOS 56 Y 57, QUE ESTABLECEN LOS
    # PLAZOS… PARA LA RESPUESTA A GLOSAS». El art. 56 es de pagos y el 57 se
    # cita solo si el plazo es el argumento (regla 8.quaterdecies del system
    # prompt, que ya los describe bien). En una ratificada el plazo lo pide el
    # agente conciliador.
    #
    # 14-10-2026 (batería b5dd0fd1, H03): iba como norma PRIMARIA, «citar
    # explícitamente», en toda causal, y la IA, obligada a citarla, le inventaba
    # el contenido para que viniera al caso: «REGULA LA COBERTURA DE
    # MEDICAMENTOS» (N11-1), «PROHÍBE EXIGIR AUTORIZACIONES PREVIAS» (N12-3),
    # «PROHÍBE EXIGIR DOCUMENTACIÓN ADICIONAL» (N13-3). Ahora va como lo que es,
    # con la misma fórmula de la PROHIBICIÓN ABSOLUTA del system prompt.
    resultado["marco"].append(
        "Resolución 2284/2023 MinSalud (Manual Único de Devoluciones, Glosas y "
        "Respuestas): define los códigos de glosa y de respuesta y el trámite; no "
        "establece coberturas, exclusiones ni reglas de pago. Nómbrala para la causal y "
        "el trámite, y no le atribuyas nada más"
    )

    # Especializado por tipo
    if prefijo == "TA":  # Tarifas
        resultado["normas_primarias"].append(
            "Art. 871 Código de Comercio (buena fe en la celebración y ejecución del contrato)"
        )
        resultado["normas_primarias"].append(
            "Art. 1602 Código Civil (contrato legalmente celebrado es ley para las partes)"
        )
        resultado["normas_secundarias"].append(
            "Circular Externa 047 de 2025 MinSalud (Manual Tarifario SOAT 2026 indexado a UVB; "
            "UVB 2026 = $12.110)"
        )
        resultado["normas_secundarias"].append("Decreto 780 de 2016 (marco general sector salud)")
        resultado["evitar"].append(
            "jurisprudencia de urgencias — NO aplica a controversia tarifaria"
        )
        resultado["evitar"].append("jurisprudencia de autonomía médica — NO aplica a tarifas")
    elif prefijo == "SO":  # Soportes
        # 13-10-2026 (batería 9c39ebc3, BA-12 y BB-10): decía «Art. 3 (historia
        # clínica como documento de plena prueba médico-legal)» y la IA lo
        # copiaba. El art. 3 es el de las características, y ninguno de los
        # dos dice «plena prueba»; la regla 8.quaterdecies lo prohíbe. Ahora,
        # lo que dice el art. 1, que llega literal en el prompt.
        # 14-10-2026 (batería b5dd0fd1, H14): decía «…sometido a reserva: prueba
        # documental idónea de la atención», y los dos puntos hacían pasar la
        # calificación por texto del artículo: «ART. 1, QUE RECONOCE LA
        # HISTORIA CLÍNICA COMO PRUEBA DOCUMENTAL IDÓNEA» (N08-2, N14-1). El
        # art. 1 solo la define; que sea la prueba idónea lo sostiene el
        # hospital (regla 8.quaterdecies d), no la resolución.
        # 09-12-2026 — P-61 (G-73, Yesid: «Ninguna norma, solo el ofrecimiento del
        # soporte: no se cita lo que no aplica»). Si la glosa pide solo la orden
        # médica o el resultado (N08), ni la historia clínica ni el RIPS vienen al
        # caso: no va ninguna. Lo decide la misma función que el prompt.
        from app.services.glosa_ia_prompts import la_glosa_pide_la_orden_o_el_resultado

        if not la_glosa_pide_la_orden_o_el_resultado(codigo_glosa, texto_glosa):
            resultado["normas_primarias"].append(
                "Resolución 1995 de 1999 Art. 1 (define la historia clínica: documento "
                "privado, obligatorio y sometido a reserva)"
            )
            resultado["normas_primarias"].append(
                "Res. 948/2026 (RIPS como soporte de la factura electrónica; "
                "Res. 2275/2023 si el servicio es anterior al 14-05-2026)"
            )
        # 28-10-2026: aquí iba «Circular 030 de 2013 MinSalud (errores formales
        # subsanables…)». Esa circular es de aclaración de cartera y no trata de
        # errores formales (texto oficial, normograma de la Supersalud).
    elif prefijo == "AU":  # Autorización
        # 24-09-2026 (AU0601 y AU0602 de la HUS0000538275). El art. 168 iba como
        # norma primaria de TODA glosa AU, también en una cirugía programada que
        # discutía la diferencia con lo autorizado. Solo si viene al caso, con la
        # regla del prompt; sin el texto de la glosa, queda como antes. A una
        # ARL, nunca: la regla ARL prohíbe el art. 168 como fundamento.
        #
        # 14-10-2026 (decisión de Yesid, H09 de la batería b5dd0fd1): «El art.
        # 168 de la Ley 100 deja de citarse en FOMAG y en los demás regímenes del
        # art. 279.» Ahí, en una urgencia, va el art. 14 de la Ley 1751 de 2015
        # («la urgencia no requiere autorización»), sin comillas: el motor no
        # tiene su texto literal. Lo decide la misma función que el prompt.
        from app.services.glosa_ia_prompts import (
            el_art_168_viene_al_caso,
            es_regimen_del_art_279,
            la_urgencia_viene_al_caso,
        )

        # 09-12-2026 — P-141 (G-73): a la ARL, lo mismo que a los regímenes del art. 279
        # («No se cita en ARL: manda MG-09»).
        if es_arl or es_regimen_del_art_279(regimen):
            if texto_glosa is not None and la_urgencia_viene_al_caso(texto_glosa):
                resultado["normas_primarias"].append(
                    "Art. 14 Ley 1751 de 2015 (Estatutaria: la atención de urgencia no "
                    "requiere autorización; nómbralo sin comillas)"
                )
        elif not es_arl and (texto_glosa is None or el_art_168_viene_al_caso(texto_glosa)):
            resultado["normas_primarias"].append(
                "Art. 168 Ley 100 de 1993 (atención inicial de urgencias sin autorización previa)"
            )
            resultado["jurisprudencia"].append(
                "Art. 168 Ley 100/1993 (la urgencia no requiere contrato ni orden previa)"
            )
    elif prefijo in ("CL", "PE"):  # Pertinencia clínica
        resultado["normas_primarias"].append("Art. 17 Ley 1751 de 2015 (autonomía médica)")
        resultado["jurisprudencia"].append(
            "Art. 17 Ley 1751/2015 (autonomía profesional en decisiones clínicas)"
        )
    elif prefijo == "CO" and not es_arl:  # Cobertura (régimen de salud)
        # 30-09-2026 (batería de prueba): a un régimen propio no se le ordena
        # el plan de beneficios de las EPS; su bloque dice «NO por el PBS
        # regular». Van las normas de su régimen, abajo.
        # 14-10-2026 (batería b5dd0fd1, L01): decía «Resolución 5269 de 2017
        # (PBS)», derogada desde 2018, al lado del system prompt que dice que
        # está derogada; N02-3 la citó. Ahora, el plan de beneficios del año
        # del servicio, como las plantillas del banco (decisión de Yesid del
        # 05-10: «según el año del servicio»); sin el año probado, las dos.
        if not con_regimen_propio:
            resultado["normas_primarias"].append(_plan_de_beneficios(anio_del_servicio))
        resultado["normas_primarias"].append(
            "Art. 2 Ley 1751/2015 (derecho fundamental a la salud)"
        )
    elif prefijo == "FA":  # Facturación
        # 14-10-2026 (batería b5dd0fd1, H15): iba «Resolución 2275 de 2023» sin
        # la Res. 948 de 2026 que la derogó, y en toda glosa FA. Ahora la misma
        # regla de fecha que en SO, y solo cuando la FA es de la forma de la
        # factura: en una de cantidades o de cobro doble no viene al caso (N15).
        from app.services.few_shot_gold import objecion_fa_que_no_es_de_forma

        if not objecion_fa_que_no_es_de_forma(codigo_glosa, texto_glosa):
            resultado["normas_primarias"].append(
                "Res. 948/2026 (factura electrónica de venta; Res. 2275/2023 si el "
                "servicio es anterior al 14-05-2026)"
            )
        # 28-10-2026: sin la «Circular 030 de 2013 (errores formales
        # subsanables)», que no trata de eso (ver arriba, en SO).

    # Riesgos laborales: las mismas normas del bloque ARL del prompt
    # (`glosa_ia_prompts.REGIMEN_ESPECIAL`), donde se quitaron las del régimen
    # de salud (cobertura y autorización). La prohibición NO nombra
    # resoluciones del plan de beneficios: el 05-08 una que las nombraba para
    # prohibirlas terminó citada en el dictamen.
    if es_arl:
        if prefijo in ("CO", "AU"):
            resultado["normas_primarias"].append(
                "Decreto-Ley 1295 de 1994 (Sistema General de Riesgos Profesionales)"
            )
            resultado["normas_primarias"].append(
                "Ley 1562 de 2012 (modifica el Sistema de Riesgos Laborales)"
            )
        resultado["evitar"].append(
            "el plan de beneficios en salud (PBS, UPC) y sus resoluciones — en riesgos "
            "laborales la cobertura es integral y ajena al plan de beneficios"
        )

    # Régimenes especiales. 30-09-2026 (batería de prueba, B08 y B32): al
    # FOMAG y al PPL también se les ordenaba el Decreto 1795 de 2000 y el
    # Acuerdo 002 de 2001, que son del sistema de salud de las Fuerzas
    # Militares y la Policía. Cada uno lleva ahora las normas de SU régimen,
    # las mismas que ordenan su bloque (`glosa_ia_prompts.REGIMEN_ESPECIAL`) y
    # el módulo de cobertura del system prompt.
    #
    # 14-10-2026 (batería b5dd0fd1, CON-05 y H03): pasan de «citar
    # explícitamente» a marco del régimen, que se nombra sin atribuirle
    # contenido. Del texto de esas normas el motor no tiene nada (del Decreto
    # 1795 y de la Ley 1709, un artículo cada uno), y obligada a citarlas la IA
    # les inventaba lo que necesitaba: «EL DECRETO 3752… CONFIRMA QUE LOS
    # DOCENTES… NO ESTÁN SUJETOS A TRÁMITES DE AUTORIZACIÓN» (N12-2). Es la
    # misma lección del 13-10 (BA-17) en el bloque del régimen del prompt.
    if es_magisterio:
        resultado["marco"].append(
            "Ley 91 de 1989 (Fondo Nacional de Prestaciones Sociales del Magisterio)"
        )
        resultado["marco"].append("Decreto 3752 de 2003 (Plan de Salud del Magisterio)")
    elif es_ppl:
        resultado["marco"].append(
            "Ley 1709 de 2014 (respaldo legal de la atención en salud de la población "
            "privada de la libertad)"
        )
        resultado["marco"].append(
            "La resolución del modelo de atención en salud PPL vigente a la fecha del "
            "servicio: Res. 1099 de 2026 desde junio de 2026; Res. 5159 de 2015 antes"
        )
    elif es_ffmm_o_policia:
        # 14-10-2026 (batería b5dd0fd1): como marco, sin atribuirles contenido
        # (CON-05), y con el nombre que trae el corpus (Ley 352 de 1997), que es el
        # del sistema de las dos: a la Policía le llegaba «Subsistema de Salud de
        # las Fuerzas Militares» y N10-2 escribió «RÉGIMEN MILITAR» (N10-C).
        resultado["marco"].append(
            "Decreto 1795 de 2000 (Sistema de Salud de las Fuerzas Militares y de la "
            "Policía Nacional, SSMP)"
        )
        resultado["marco"].append(
            "Acuerdo 002 de 2001 del Consejo Superior de Salud de las Fuerzas Militares y "
            "de la Policía Nacional (CSSMP)"
        )
    if con_regimen_propio:
        resultado["evitar"].append(
            "T-760/2008 — Esa sentencia regula el sistema general SGSSS, no aplica a este "
            "régimen especial"
        )
        # Al PPL no: su bloque dice que NO se rige SOLO por el PBS regular.
        if prefijo == "CO" and not es_ppl:
            resultado["evitar"].append(
                "el plan de beneficios de las EPS (PBS, UPC) — este régimen tiene su propio "
                "plan de salud"
            )

    # Ratificación: agregar cita de conciliación obligatoria
    if es_ratif:
        resultado["normas_primarias"].append(
            "Art. 23 Decreto 4747 de 2007 (trámite de glosas y escalamiento a la SuperSalud)"
        )

    return resultado


def _plan_de_beneficios(anio_del_servicio: int | None) -> str:
    """La norma del plan de beneficios del año del servicio (14-10-2026, L01).

    La misma tabla que las plantillas del banco (`few_shot_gold`), para que el
    agente jurídico y la plantilla digan lo mismo.
    """
    from app.services.few_shot_gold import (
        _PLAN_DE_BENEFICIOS_DE_OTRO_ANIO,
        _PLAN_DE_BENEFICIOS_POR_ANIO,
        PLAN_DE_BENEFICIOS_SIN_FECHA,
    )

    if anio_del_servicio is None:
        return (
            f"{PLAN_DE_BENEFICIOS_SIN_FECHA} — Plan de Beneficios en Salud del año del "
            "servicio; el motor no tiene ese año probado"
        )
    norma = _PLAN_DE_BENEFICIOS_POR_ANIO.get(int(anio_del_servicio))
    if norma:
        return f"{norma} (Plan de Beneficios en Salud de {int(anio_del_servicio)})"
    return _PLAN_DE_BENEFICIOS_DE_OTRO_ANIO.capitalize()


# ─── Agente Clínico ─────────────────────────────────────────────────────────


def agente_clinico(cups: str, servicio: str, tipo_servicio: str = "") -> dict:
    """Analiza pertinencia clínica: es urgencia, ambulatorio, hospitalario,
    diagnóstico, procedimiento. Informa a la IA qué soportes justificarían
    el servicio.

    Output:
      - categoria: URGENCIA | CONSULTA | APOYO_DX | HOSPITALARIO | CIRUGIA | OTRO
      - soportes_esperados: lista textual
      - justificacion_inherente: bool (si el servicio justifica por sí mismo)
    """
    s = (servicio or "").upper()
    c = (cups or "").upper()

    categoria = "OTRO"
    soportes = ["Historia clínica institucional", "RIPS radicados", "Factura electrónica"]
    inherente = False

    if any(k in s for k in ("URGENCIA", "URGENTE", "EMERGENCIA")):
        categoria = "URGENCIA"
        soportes.append("Epicrisis o resumen de atención de urgencias")
        inherente = True
    elif "CONSULTA" in s:
        categoria = "CONSULTA"
        soportes.append("Nota de consulta médica especializada o general")
    elif any(
        k in s
        for k in (
            "ESTUDIO",
            "RADIOGRAF",
            "TOMOGRAF",
            "RESONAN",
            "ECOGRAF",
            "BIOPSIA",
            "LABORATORIO",
        )
    ):
        categoria = "APOYO_DX"
        soportes.append("Orden médica + resultado del estudio")
    elif any(k in s for k in ("CIRUG", "PROCEDIMIENTO", "ABLACION", "IMPLANT", "RESEC", "ARTROD")):
        categoria = "CIRUGIA"
        soportes.append("Descripción quirúrgica + nota operatoria")
        soportes.append("Consentimiento informado")
    elif any(k in s for k in ("HOSPITALIZ", "INTERNACION", "ESTANCIA")):
        categoria = "HOSPITALARIO"
        soportes.append("Historia de hospitalización + epicrisis de egreso")

    # Sufijo H (tarifa institucional propia) → agregar referencia específica
    if c.endswith("H") or re.search(r"H\d$", c):
        soportes.append("Referencia a Resolución 054/2026 + 124/2026 ESE HUS (código IPS propio)")

    return {
        "categoria": categoria,
        "soportes_esperados": soportes,
        "justificacion_inherente": inherente,
    }


# ─── Agente Tarifario ───────────────────────────────────────────────────────


def agente_tarifario(
    modalidad: str,
    factor_ajuste: float = 0.0,
    valor_pactado: float = 0.0,
    tipo_tarifa: str = "VALOR_FIJO",
    valor_facturado: float = 0.0,
    valor_reconocido: float = 0.0,
) -> dict:
    """Calcula SOAT/SMDLV/factor con precisión matemática. Produce un texto
    listo para inyectar en el prompt de la IA con los números correctos.

    `tipo_tarifa="REFERENCIA"` (13-10-2026): `valor_pactado` es la tarifa del
    catálogo oficial del hospital, no la de un contrato.

    Devuelve:
      - resumen: string técnico para el prompt
      - interpretacion_hus: valor SOAT base implícito según HUS
      - interpretacion_eps: idem EPS
      - diferencia_pesos: |facturado - reconocido|
      - recomendacion: DEFENDER | REVISAR (desde el 26-11-2026, MG-25, nunca
        ACEPTAR_PARCIAL: desde el motor no se acepta nada)
    """
    from app.services.uvb import UVB_2026

    modalidad_up = (modalidad or "").upper()
    tipo_tarifa = (tipo_tarifa or "VALOR_FIJO").upper()
    diferencia = (
        abs(valor_facturado - valor_reconocido) if valor_facturado and valor_reconocido else 0.0
    )

    # 13-10-2026 (batería 9c39ebc3, BA-07). Sin ningún dato de tarifa —las
    # glosas de soportes, autorización o cobertura— el bloque decía «MODALIDAD:
    # NO ESPECIFICADA / Valor pactado contractual: $0»: una tarifa en una causal
    # que no es de tarifa, y un cero que en este motor quiere decir «no se
    # sabe». Sin datos no hay nada que decir, y el bloque no va.
    if not (
        (modalidad or "").strip()
        or factor_ajuste
        or valor_pactado
        or valor_facturado
        or valor_reconocido
        or tipo_tarifa == "SOAT_PORCENTAJE"
    ):
        return {
            "resumen": "",
            "interpretacion_hus": 0.0,
            "interpretacion_eps": 0.0,
            "diferencia_pesos": 0.0,
            "recomendacion": "REVISAR",
        }

    resumen = f"MODALIDAD: {modalidad or 'NO ESPECIFICADA'}\n"

    if tipo_tarifa == "REFERENCIA":
        # 13-10-2026 (batería 9c39ebc3, BB-2; decisión de Yesid del 09-10:
        # «institucional, como referencia»). Sin el CUPS en el anexo del
        # contrato, `glosa_service` trae la tarifa del catálogo oficial del
        # hospital, y aquí entraba como «Valor pactado fijo» con DEFENDER si lo
        # facturado coincidía. Coincidir con la propia tarifa del hospital no
        # prueba nada frente a la entidad: lo revisa el auditor.
        resumen += (
            f"Tarifa de referencia (no pactada): ${valor_pactado:,.0f}\n"
            "Es la del catálogo oficial del hospital, no la de un contrato: no la "
            "llames «pactada».\n"
        )
        return {
            "resumen": resumen.strip(),
            "interpretacion_hus": round(valor_facturado, 2),
            "interpretacion_eps": round(valor_reconocido, 2),
            "diferencia_pesos": round(diferencia, 2),
            "recomendacion": "REVISAR",
        }

    if "SOAT" in modalidad_up or tipo_tarifa == "SOAT_PORCENTAJE":
        mult = 1 + float(factor_ajuste or 0.0) / 100.0
        interp_hus = valor_facturado / mult if (valor_facturado > 0 and mult > 0) else 0.0
        interp_eps = valor_reconocido / mult if (valor_reconocido > 0 and mult > 0) else 0.0
        resumen += (
            f"Marco: Circular 047/2025 MinSalud — Manual SOAT 2026 (UVB = ${UVB_2026:,})\n"
            f"Fórmula pactada: SOAT_vigente × {mult:.3f} (factor {factor_ajuste}%)\n"
        )
        if interp_hus > 0:
            resumen += f"SOAT base implícito HUS: ${interp_hus:,.0f}\n"
        if interp_eps > 0:
            resumen += f"SOAT base implícito EPS: ${interp_eps:,.0f}\n"
            resumen += (
                f"Discrepancia: HUS interpreta SOAT base ${interp_hus:,.0f} vs "
                f"EPS ${interp_eps:,.0f}.\n"
            )
        recomendacion = "DEFENDER" if diferencia > 0 and interp_hus > interp_eps else "REVISAR"
    elif (
        "PROPIA" in modalidad_up or "MANUAL HUS" in modalidad_up or "INSTITUCIONAL" in modalidad_up
    ):
        resumen += (
            # 09-12-2026 (P-104, G-73): el escrito dice que el valor sale de la
            # resolución, sin la multiplicación del factor por el SMDLV.
            f"Marco: Res. 054/2026 ESE HUS (listado unificado) + Res. 124/2026 ESE HUS "
            f"(nuevos códigos). El valor de cada código está en pesos en la resolución: "
            f"di que sale de ahí, sin escribir la multiplicación por el SMDLV.\n"
            f"Valor pactado fijo: ${valor_pactado:,.0f}\n"
        )
        interp_hus = valor_facturado
        interp_eps = valor_reconocido
        if abs(valor_facturado - valor_pactado) < max(1.0, valor_pactado * 0.005):
            recomendacion = "DEFENDER"
        elif valor_facturado > valor_pactado and diferencia <= valor_facturado:
            # 26-11-2026 (MG-25, P-251): antes «ACEPTAR_PARCIAL». Desde el motor no se
            # acepta nada: lo revisa el auditor y el escrito defiende todo.
            recomendacion = "REVISAR"
        else:
            recomendacion = "REVISAR"
    else:
        # Valor fijo desconocido
        interp_hus = valor_facturado
        interp_eps = valor_reconocido
        resumen += f"Valor pactado contractual: ${valor_pactado:,.0f}\n"
        recomendacion = "REVISAR"

    return {
        "resumen": resumen.strip(),
        "interpretacion_hus": round(interp_hus, 2),
        "interpretacion_eps": round(interp_eps, 2),
        "diferencia_pesos": round(diferencia, 2),
        "recomendacion": recomendacion,
    }


# ─── Agente Conciliador ─────────────────────────────────────────────────────


def agente_auditor_eps(dictamen: str, codigo_glosa: str, eps: str) -> dict:
    """Lee el dictamen como lo leería el auditor de la EPS: buscando por dónde
    tumbarlo.

    26-08-2026, de las propuestas al motor. Los defectos graves de esta semana
    los encontraron tres auditorías DESPUÉS de que los dictámenes salieran.
    Cada ronda costó un día de correcciones sobre documentos ya entregados.

    Las revisiones que ya existían son de CUMPLIMIENTO: que la apertura sea la
    correcta, que la extensión alcance, que no haya placeholders. Ninguna
    preguntaba lo único que importa del otro lado de la mesa: «¿por dónde
    tumbaría yo esta respuesta?».

    Este agente hace esa pregunta, y la hace sobre los seis flancos por los que
    de verdad se cayeron los dictámenes de agosto — no sobre una lista teórica.
    Devuelve la lista de flancos a revisar; quien la usa decide si la inyecta
    al prompt o la muestra como aviso al gestor.
    """
    prefijo = (codigo_glosa or "")[:2].upper()
    d = (dictamen or "").upper()
    flancos: list[dict] = []

    def _flanco(nombre: str, como_lo_tumbo: str, disparado: bool) -> None:
        if disparado:
            flancos.append({"flanco": nombre, "como_lo_tumbaria": como_lo_tumbo})

    # 1. La cita que no dice lo que se le atribuye. Fue el defecto más repetido:
    #    GL-127 le atribuyó al Art. 57 una regla de carga de la prueba que no
    #    tiene; GL-124, al Art. 2 de la Ley 100 una regla tarifaria.
    _flanco(
        "una norma citada para algo que no dice",
        "Abro el artículo. Si no dice lo que ustedes le atribuyen, la respuesta "
        "entera pierde credibilidad y ratifico.",
        bool(re.search(r"ART[ÍI]?CULO|ART\.\s*\d", d)),
    )

    # 2. Afirmar el contenido de un soporte que nadie anexó.
    _flanco(
        "afirmar lo que no se probó",
        "Pido el soporte. Si el dictamen dice que la historia clínica registra "
        "algo y la historia no vino, esa afirmación no existe para mí.",
        bool(re.search(r"HISTORIA CL[ÍI]NICA|EPICRISIS|SE EVIDENCIA|CONSTA EN|SE REGISTR", d)),
    )

    # 3. Contradecirse dentro del mismo documento. Basta con leer las dos
    #    mitades: no hay que discutir el fondo.
    _flanco(
        "el documento se contradice solo",
        "Leo las dos mitades. Si dice que no hay contrato pactado y luego invoca "
        "una cláusula, o dice que un contrato está vigente y da una fecha ya "
        "pasada, tumbo sin entrar en el fondo.",
        bool(re.search(r"SIN CONTRATO|VIGENTE|CL[ÁA]USULA|PACTAD", d)),
    )

    # 4. Un código que no existe o que no es de ese sistema.
    _flanco(
        "un código que no cruza contra mi sistema",
        "Cruzo el CUPS. Si no existe, o es un código institucional suyo "
        "presentado como CUPS, ratifico la glosa completa.",
        bool(re.search(r"\bCUPS\b", d)),
    )

    # 5. El plazo citado al revés — le regala la extemporaneidad a la entidad.
    _flanco(
        "el plazo, contado al revés",
        "Si el dictamen dice que ustedes tienen menos días de los que la ley les "
        "da, uso sus propias palabras para alegar que respondieron tarde.",
        bool(re.search(r"D[ÍI]AS H[ÁA]BILES|PLAZO|T[ÉE]RMINO|EXTEMPOR", d)),
    )

    # 6. No responder la causal que se puso. En auditoría, callar es conceder.
    _flanco(
        "no contestó la causal que puse",
        f"Yo glosé por {codigo_glosa or 'esta causal'}. Si la respuesta discute "
        "otra cosa, la doy por no contestada y descuento.",
        True,
    )

    return {
        "eps": (eps or "").upper(),
        "codigo": (codigo_glosa or "").upper(),
        "familia": prefijo,
        "flancos": flancos,
        "instruccion": (
            "Antes de radicar, lea el dictamen como si fuera el auditor de la "
            "entidad y busque por cuál de estos flancos lo tumbaría."
        ),
    }


def agente_conciliador(tono: str, etapa: str) -> dict:
    """Ajusta tono y estructura final del dictamen.

    Devuelve lineamientos textuales que la IA debe respetar al generar
    el argumento.
    """
    tono = (tono or "conciliador").lower().strip()
    etapa = (etapa or "").upper()
    es_ratif = "RATIF" in etapa

    resultado = {
        "cierre_sugerido": ("Comunicaciones: cartera@hus.gov.co, glosasydevoluciones@hus.gov.co"),
        "lineamientos": [],
    }

    if es_ratif:
        resultado["lineamientos"].append(
            "Tono firme pero institucional. Referenciar la respuesta inicial."
        )
        resultado["lineamientos"].append(
            "Incluir cita explícita al Art. 57 Ley 1438/2011 (plazo conciliación)."
        )
        # 09-12-2026 (P-48, G-73): la frase de MG-07, la misma del prompt.
        resultado["lineamientos"].append(
            "Cierre obligatorio: 'Se solicita el levantamiento de la glosa ratificada; "
            "de no hacerlo, se acudirá a la conciliación y, de ser necesario, a la "
            "Superintendencia Nacional de Salud.'"
        )
    elif tono == "firme":
        resultado["lineamientos"].append(
            "Sube intensidad argumentativa sin cruzar a hostil. Usa 'NO SE AJUSTA A "
            "DERECHO', 'CARECE DE RESPALDO NORMATIVO', 'SE INSTA AL PRONUNCIAMIENTO "
            "DEFINITIVO'."
        )
    elif tono == "neutral":
        resultado["lineamientos"].append(
            "Registro técnico-jurídico sin suavizadores ('respetuosamente', "
            "'cordialmente'). Directo pero institucional."
        )
    else:  # conciliador (default)
        resultado["lineamientos"].append(
            "Usa 'SE SOLICITA RESPETUOSAMENTE', 'AMERITA REVISIÓN', 'REQUIERE "
            "MAYOR SUSTENTO'. Evita imperativos duros."
        )

    # 13-10-2026 (batería 9c39ebc3, CIT-10 y BA-12): aquí se pedía en TODA
    # glosa «el párrafo estándar de plazo Art. 57 Ley 1438 + silencio
    # favorable», con los correos de Cartera. Chocaba con el resto del prompt:
    # el silencio de la entidad no es aceptación (regla 8.undecies; Yesid, 05-10
    # y 09-10: el silencio positivo se borra), y el P4 del encabezado de Groq
    # pide «sin plazos, sin correos» salvo en una glosa ratificada o
    # extemporánea. Ahora va con esa misma condición. Si la glosa llegó tarde
    # no lo sabe este agente: lo dice el caso («EXTEMPORÁNEA» en DATOS DEL CASO).
    if es_ratif:
        resultado["lineamientos"].append(
            "Justo antes de la petición, escribe los correos del cierre."
        )
    else:
        resultado["lineamientos"].append(
            "Sin plazos, sin correos y sin escalera procesal en el cierre. Solo si el caso es "
            "una glosa EXTEMPORÁNEA, escribe el párrafo del plazo del Art. 57 Ley 1438/2011 y, "
            "justo antes de la petición, los correos del cierre."
        )
    return resultado


# ─── Orquestador ────────────────────────────────────────────────────────────


def orquestar_dictamen(
    codigo_glosa: str,
    eps: str,
    cups: str = "",
    servicio: str = "",
    etapa: str = "INICIAL",
    tono: str = "conciliador",
    tipo_servicio: str = "",
    modalidad: str = "",
    factor_ajuste: float = 0.0,
    valor_pactado: float = 0.0,
    tipo_tarifa: str = "VALOR_FIJO",
    valor_facturado: float = 0.0,
    valor_reconocido: float = 0.0,
    texto_glosa: str | None = None,
    fecha_hecho=None,
    sin_soportes: bool = False,
    anio_del_servicio: int | None = None,
) -> str:
    """Combina la salida de los 4 agentes en un bloque de contexto que se
    inyecta al user_prompt del LLM. El LLM recibe toda esta info curada
    antes de redactar el argumento final.

    `sin_soportes` (13-10-2026, batería 9c39ebc3, N08): la factura no tiene
    ningún soporte a la vista. La lista del agente clínico no se rotula
    «Soportes esperados en el expediente», que la IA leía como «están».

    Retorna un string listo para concatenar al user_prompt.
    """
    jur = agente_juridico(
        codigo_glosa,
        eps,
        etapa,
        texto_glosa,
        fecha_hecho=fecha_hecho,
        anio_del_servicio=anio_del_servicio,
    )
    clin = agente_clinico(cups, servicio, tipo_servicio)
    tar = agente_tarifario(
        modalidad=modalidad,
        factor_ajuste=factor_ajuste,
        valor_pactado=valor_pactado,
        tipo_tarifa=tipo_tarifa,
        valor_facturado=valor_facturado,
        valor_reconocido=valor_reconocido,
    )
    conc = agente_conciliador(tono, etapa)

    bloque = ["\n═══ BLOQUE MULTI-AGENTE (usa en este orden) ═══"]

    # Agente Jurídico
    bloque.append("\n[AGENTE JURÍDICO]")
    if jur["normas_primarias"]:
        bloque.append("Normas PRIMARIAS (citar explícitamente):")
        for n in jur["normas_primarias"]:
            bloque.append(f"  • {n}")
    # 14-10-2026 (batería b5dd0fd1, H03 y CON-05): las que se nombran por su
    # materia, sin la orden de citarlas y sin atribuirles contenido.
    if jur.get("marco"):
        bloque.append(
            "Marco (nómbralas por su materia, sin atribuirles un contenido que no esté "
            "en este prompt):"
        )
        for n in jur["marco"]:
            bloque.append(f"  • {n}")
    if jur["normas_secundarias"]:
        bloque.append("Normas SECUNDARIAS (refuerzos):")
        for n in jur["normas_secundarias"]:
            bloque.append(f"  • {n}")
    if jur["jurisprudencia"]:
        bloque.append("Jurisprudencia:")
        for j in jur["jurisprudencia"]:
            bloque.append(f"  • {j}")
    if jur["evitar"]:
        bloque.append("NO CITES (no aplica a este caso):")
        for e in jur["evitar"]:
            bloque.append(f"  ✗ {e}")

    # Agente Clínico
    bloque.append(f"\n[AGENTE CLÍNICO] Categoría: {clin['categoria']}")
    if clin["justificacion_inherente"]:
        bloque.append(
            "  → El servicio tiene justificación clínica inherente (no requiere autorización previa)"
        )
    # 13-10-2026 (batería 9c39ebc3, decisión de Yesid sobre lo exigible): esta
    # lista NO es la de la norma. Lo exigible es el Anexo 1 de la Res. 1885 de
    # 2024 (el bloque «QUÉ SOPORTES EXIGE LA NORMA»): para un hemograma trae la
    # orden y el resultado, que esta lista no tiene, y no trae la historia
    # clínica. Rotulada «que exige la norma» (primera tanda del 13-10), le decía
    # a la IA que lo exigible es esto: la misma lista cerrada que escribió N08-2
    # («EL RIPS Y LA FACTURA ELECTRÓNICA CONSTITUYEN LOS DOCUMENTOS EXIGIBLES»),
    # y que ahora deja el escrito NO LISTO.
    bloque.append(
        "  Soportes que respaldarían el caso — ninguno a la vista: ofrécelos, no digas que están:"
        if sin_soportes
        else "  Soportes esperados en el expediente:"
    )
    for s in clin["soportes_esperados"]:
        bloque.append(f"    - {s}")

    # Agente Tarifario
    if tar.get("resumen"):
        bloque.append("\n[AGENTE TARIFARIO]")
        for linea in tar["resumen"].split("\n"):
            bloque.append(f"  {linea}")
        bloque.append(f"  Recomendación tarifaria: {tar['recomendacion']}")

    # Agente Conciliador
    bloque.append("\n[AGENTE CONCILIADOR]")
    for l in conc["lineamientos"]:
        bloque.append(f"  • {l}")
    bloque.append(
        f"  Correos del cierre (solo en glosa RATIFICADA o EXTEMPORÁNEA): {conc['cierre_sugerido']}"
    )

    bloque.append("═══════════════════════════════════════════")
    return "\n".join(bloque)
