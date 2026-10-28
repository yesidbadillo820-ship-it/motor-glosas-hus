"""Conciliador IA — preparador de audiencias de conciliación.

Cuando una glosa va a mesa de conciliación (Art. 23 Decreto 4747/2007),
el gestor llega a la audiencia con:
  • Posibles contraargumentos de la EPS basados en el histórico contra
    esa misma EPS para el mismo código de glosa.
  • Respuesta sugerida a cada contraargumento (texto listo para usar).
  • Valor mínimo aceptable según margen de defensa.
  • Recomendación táctica: si conviene firme defensa, si conviene
    aceptar parcial, si conviene escalar a SuperSalud.

No reemplaza al abogado — le da contexto + munición lista para que la
audiencia sea más eficiente.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


# Catálogo de contraargumentos típicos por tipo de glosa, con respuestas
# sugeridas. La IA luego personaliza según el caso concreto.
_CONTRAARGUMENTOS_PLANTILLA = {
    "TA": [
        {
            "titulo": "La EPS dirá: 'el valor cobrado excede la tarifa pactada'",
            "respuesta_sugerida": (
                "Mostrar el contrato vigente (cláusula tarifaria) y la "
                "factura. Si la diferencia es por SOAT base distinto, "
                "citar Circular 047/2025 MinSalud (UVB 2026 = $12.110)."
            ),
        },
        {
            "titulo": "La EPS dirá: 'el descuento contractual no se aplicó'",
            "respuesta_sugerida": (
                "Probar matemáticamente: facturado / tarifa_SOAT_base = "
                "(1 + factor_pactado). Si HUS aplicó correctamente, la "
                "objeción carece de fundamento."
            ),
        },
        {
            "titulo": "La EPS dirá: 'no hay contrato firmado'",
            "respuesta_sugerida": (
                "Aportar minuta o acta de negociación tarifaria firmada "
                "por ambas partes. Art. 871 C.Comercio: la buena fe "
                "contractual rige aún sin formalidades estrictas."
            ),
        },
    ],
    "FA": [
        {
            "titulo": "La EPS dirá: 'falta soporte de la prestación'",
            "respuesta_sugerida": (
                "Aportar historia clínica completa (Res. 1995/1999 — "
                "plena prueba), RIPS radicados (Res. 948/2026; Res. 2275/2023 "
                "si el servicio es anterior al 14-05-2026), factura "
                "electrónica (Res. 948/2026; Res. 2275/2023 si el servicio es\n"
                "anterior al 14-05-2026)."
            ),
        },
        {
            "titulo": "La EPS dirá: 'errores formales en facturación'",
            # 28-10-2026: decía «Circular 030/2013: …». Esa circular es de
            # aclaración de cartera y no trata de errores formales (texto
            # oficial, normograma de la Supersalud): se quitó la cita.
            # P-134 (MG-16: Yesid delegó en Claude las preguntas abiertas del motor, 28-10-2026): «los errores formales son subsanables, no causan
            # glosa válida» no tiene norma que lo diga: se quitó.
            "respuesta_sugerida": (
                "La prestación efectiva del servicio genera obligación de pago."
            ),
        },
    ],
    "SO": [
        {
            "titulo": "La EPS dirá: 'soportes insuficientes'",
            "respuesta_sugerida": (
                "Historia clínica institucional como plena prueba "
                "(Res. 1995/1999). EPS tuvo 20 días hábiles para objetar "
                "(Art. 57 Ley 1438/2011) — no puede solicitar más "
                "soportes en conciliación."
            ),
        },
    ],
    "AU": [
        {
            "titulo": "La EPS dirá: 'no había autorización previa'",
            "respuesta_sugerida": (
                "Atención por urgencia vital — Art. 168 Ley 100/1993 + "
                "Art. 168 Ley 100/1993: las urgencias no requieren "
                "autorización. Mostrar registro de triage."
            ),
        },
    ],
    "CL": [
        {
            "titulo": "La EPS dirá: 'no hay pertinencia clínica'",
            "respuesta_sugerida": (
                "Autonomía médica protegida por Art. 17 Ley 1751/2015. "
                "El criterio del médico tratante prevalece. La historia "
                "clínica soporta la decisión clínica."
            ),
        },
    ],
}


# 14-10-2026 (decisión de Yesid, H09 de la batería b5dd0fd1; revisión en contra
# R279-03). En FOMAG, el Dispensario y la Policía (los regímenes que el art. 279 de
# la Ley 100 deja por fuera de esa ley) la urgencia sin autorización se defiende con
# el art. 14 de la Ley Estatutaria 1751 de 2015, no con el art. 168 de la Ley 100.
_CITA_EL_168_LEY_100 = "Art. 168 Ley 100"
_URGENCIA_EN_UN_REGIMEN_DEL_279 = (
    "Atención por urgencia vital — Art. 14 Ley 1751/2015 (ley estatutaria, rige para "
    "todos los regímenes): la atención de urgencia no requiere autorización. En este "
    "régimen no se cita el Art. 168 de la Ley 100. Mostrar registro de triage."
)
_NORMA_DE_LA_URGENCIA_EN_EL_279 = "Art. 14 Ley 1751/2015 (urgencias sin autorización previa)"


def preparar_audiencia(
    db,
    glosa_id: int,
) -> dict:
    """Prepara material táctico para la audiencia de conciliación de una
    glosa específica.

    Devuelve:
      {
        "glosa_id": int,
        "codigo_glosa": str,
        "eps": str,
        "valor_objetado": float,
        "estadistica_eps": {
          "n_audiencias_previas": int,
          "tasa_levantamiento_pct": float | None,
          "patron_eps": "agresiva" | "negociadora" | "indecisa" | "sin_datos",
        },
        "contraargumentos": [
          {"titulo": str, "respuesta_sugerida": str, "frecuencia_estimada": "alta"|"media"|"baja"},
          ...
        ],
        "valor_minimo_aceptable": float,    # 0 si conviene defender íntegramente
        "recomendacion_tactica": str,       # texto plano corto
        "normas_clave": [str, ...],         # las 3-5 más relevantes
      }
    """
    from app.models.db import GlosaRecord

    g = db.query(GlosaRecord).filter(GlosaRecord.id == glosa_id).first()
    if not g:
        return {"error": "Glosa no encontrada"}

    codigo = (g.codigo_glosa or "").upper()
    tipo = codigo[:2] if len(codigo) >= 2 else ""
    eps = g.eps or ""
    valor = float(g.valor_objetado or 0)

    # Histórico de la EPS para este tipo de código
    historico = (
        db.query(GlosaRecord)
        .filter(GlosaRecord.eps == eps)
        .filter(GlosaRecord.codigo_glosa.startswith(tipo))
        .filter(GlosaRecord.estado.in_(["LEVANTADA", "ACEPTADA", "RATIFICADA"]))
        .limit(200)
        .all()
    )
    n_prev = len(historico)
    n_lev = sum(1 for h in historico if (h.estado or "").upper() == "LEVANTADA")
    n_rat = sum(1 for h in historico if (h.estado or "").upper() == "RATIFICADA")
    tasa = round(100 * n_lev / n_prev, 1) if n_prev else None

    if n_prev < 3:
        patron = "sin_datos"
    elif tasa >= 65:
        patron = "negociadora"
    elif tasa <= 30:
        patron = "agresiva"
    else:
        patron = "indecisa"

    # Copias: la frecuencia de abajo se marcaba sobre los renglones de la plantilla.
    contras = [dict(c) for c in _CONTRAARGUMENTOS_PLANTILLA.get(tipo, [])]
    # 14-10-2026 (decisión de Yesid, H09 de la batería b5dd0fd1; revisión en contra
    # R279-03): «El art. 168 de la Ley 100 deja de citarse en FOMAG y en los demás
    # regímenes del art. 279.» A esos pagadores, también lo que se le sugiere al
    # auditor para la audiencia va con el art. 14 de la Ley 1751. Los demás, igual.
    try:
        from app.services.glosa_ia_prompts import regimen_del_art_279

        del_279 = bool(regimen_del_art_279(eps, ""))
    except Exception:  # noqa: BLE001 — sin el régimen, como antes
        del_279 = False
    if del_279:
        for c in contras:
            if _CITA_EL_168_LEY_100 in c.get("respuesta_sugerida", ""):
                c["respuesta_sugerida"] = _URGENCIA_EN_UN_REGIMEN_DEL_279
    # Marcar frecuencia estimada según patrón
    for c in contras:
        c["frecuencia_estimada"] = (
            "alta" if patron == "agresiva" else "media" if patron == "indecisa" else "baja"
        )

    # Recomendación táctica
    if patron == "negociadora" or (tasa is not None and tasa >= 65):
        recomendacion = (
            f"Esta EPS levantó el {tasa:.0f}% de glosas {tipo}* en el pasado. "
            "Llegar con tono conciliador y argumentos sólidos. Probabilidad "
            "alta de levantamiento si presentás soportes completos."
        )
        valor_min = 0.0
    elif patron == "agresiva":
        recomendacion = (
            f"Esta EPS solo levantó el {tasa:.0f}% de glosas {tipo}*. "
            "Llegar con tono firme y la batería normativa completa. "
            "Si la EPS ofrece levantar parcial 70%+, considerar aceptar "
            "para evitar escalamiento a SuperSalud."
        )
        valor_min = round(valor * 0.30, 2)
    elif patron == "indecisa":
        recomendacion = (
            f"Esta EPS tiene patrón mixto ({tasa:.0f}% levantamiento). "
            "Tono neutral. Si insiste, valor mínimo aceptable 50%."
        )
        valor_min = round(valor * 0.50, 2)
    else:
        recomendacion = (
            "Sin histórico suficiente con esta EPS para predecir. "
            "Tono conciliador inicial; ajustar según reacción."
        )
        valor_min = 0.0

    # Normas clave por tipo de glosa
    normas_por_tipo = {
        "TA": [
            "Art. 1602 C.Civil (contrato como ley entre partes)",
            "Art. 871 C.Comercio (buena fe contractual)",
            "Circular 047/2025 MinSalud (Manual SOAT 2026 indexado a UVB)",
            "Res. 2284/2023 (Manual Único de Glosas)",
        ],
        # 28-10-2026: sin la Circular 030/2013, que no trata de errores formales.
        "FA": [
            "Art. 177 Ley 100/1993 (deber EPS de pagar)",
            "Res. 948/2026 (factura electrónica; Res. 2275/2023 para servicios anteriores al 14-05-2026)",
        ],
        "SO": [
            "Res. 1995/1999 (historia clínica como plena prueba)",
            "Art. 57 Ley 1438/2011 (plazo 20 días EPS para glosar)",
        ],
        "AU": [
            "Art. 168 Ley 100/1993 (urgencias)",
            "Art. 168 Ley 100/1993 (urgencias sin autorización previa)",
            "Res. 5269/2017 (PBS)",
        ],
        "CL": [
            "Art. 17 Ley 1751/2015 (autonomía médica)",
            "Sentencia T-760/2008 (obligaciones EPS)",
        ],
    }

    normas_clave = list(
        normas_por_tipo.get(
            tipo,
            [
                "Art. 57 Ley 1438/2011",
                "Art. 23 Decreto 4747/2007",
                "Res. 2284/2023 (Manual Único)",
            ],
        )
    )
    # 14-10-2026 (decisión de Yesid, H09; R279-03): sin el art. 168 en un régimen
    # del art. 279, con el art. 14 de la Ley 1751 en su lugar.
    if del_279 and any(_CITA_EL_168_LEY_100 in n for n in normas_clave):
        normas_clave = [_NORMA_DE_LA_URGENCIA_EN_EL_279] + [
            n for n in normas_clave if _CITA_EL_168_LEY_100 not in n
        ]

    return {
        "glosa_id": g.id,
        "codigo_glosa": codigo,
        "eps": eps,
        "valor_objetado": valor,
        "estadistica_eps": {
            "n_audiencias_previas": n_prev,
            "n_levantadas": n_lev,
            "n_ratificadas": n_rat,
            "tasa_levantamiento_pct": tasa,
            "patron_eps": patron,
        },
        "contraargumentos": contras,
        "valor_minimo_aceptable": valor_min,
        "recomendacion_tactica": recomendacion,
        "normas_clave": normas_clave,
    }
