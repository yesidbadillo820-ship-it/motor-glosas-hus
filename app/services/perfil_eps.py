"""
perfil_eps.py — Perfil de estilo argumental por entidad pagadora
===================================================================
Cada EPS tiene patrones característicos de auditoría: qué citan,
qué argumentos funcionan mejor, qué nivel de formalismo esperan.
Este módulo inyecta perfil específico al prompt IA para adaptar
el tono y el enfoque argumental.

Uso:
    from app.services.perfil_eps import perfil_para_eps
    perfil = perfil_para_eps("NUEVA EPS")
"""

from __future__ import annotations


# Perfiles por EPS/pagador — observaciones institucionales del área de
# cartera HUS sobre qué funciona mejor con cada entidad.
PERFILES_EPS: dict[str, dict] = {
    "NUEVA EPS": {
        "estilo": "formal-normativo",
        "caracteristicas": (
            "Auditoría enfocada en revisión normativa (Res. 2284/2023). "
            "Responden bien a argumentos con cita textual de la norma y "
            "respaldo de historia clínica. Sensibles a argumentos sobre "
            "autonomía médica cuando hay soporte clínico documentado."
        ),
        "tactica_recomendada": (
            "Cita textual de artículos + referencia explícita a Res. 2284/2023 "
            "para desvirtuar la causal de glosa + anclaje en historia clínica."
        ),
        "evitar": (
            "Evitar tono confrontacional en respuesta inicial — ratifican "
            "cuando perciben hostilidad. Preferir 'se sustenta técnicamente' "
            "sobre 'la EPS se equivoca'."
        ),
        "cierre_preferido": "invitación a conciliación técnica",
        # 14-10-2026 (batería b5dd0fd1, SM-06): sin soportes a la vista (ver
        # `bloque_perfil_para_prompt`).
        "caracteristicas_sin_soportes": (
            "Auditoría enfocada en revisión normativa (Res. 2284/2023). "
            "Responden bien a argumentos que delimitan la causal con la norma."
        ),
        "tactica_recomendada_sin_soportes": (
            "Referencia explícita a Res. 2284/2023 para desvirtuar la causal de "
            "glosa. No tienes la historia clínica a la vista: no digas qué "
            "contiene; ofrécela."
        ),
    },
    "COOSALUD": {
        "estilo": "administrativo",
        "caracteristicas": (
            "Auditoría con alto volumen — revisan plantillas rápido. "
            "Responden bien a argumentos concretos con cifras exactas y "
            "cálculos tarifarios visibles. Aprecian estructura clara."
        ),
        "tactica_recomendada": (
            "Estructura muy clara (encabezados implícitos), cifras exactas, "
            "referencia directa al contrato vigente y tarifario pactado."
        ),
        "evitar": "Argumentación muy extensa sin cifras concretas.",
        "cierre_preferido": "solicitud directa de reconocimiento con monto específico",
    },
    "COMPENSAR": {
        "estilo": "técnico-clínico",
        "caracteristicas": (
            "Auditoría con fuerte componente clínico. Piden justificación "
            "médica detallada. Responden bien a citación de historia clínica "
            "con datos específicos."
        ),
        "tactica_recomendada": (
            "Cita de historia clínica con folios, médico tratante, diagnóstico "
            "CIE-10 y procedimiento CUPS específico."
        ),
        "evitar": "Argumentos exclusivamente contractuales sin soporte clínico.",
        "cierre_preferido": "invitación a mesa de auditoría médica conjunta",
        # 14-10-2026 (batería b5dd0fd1, SM-06): sin soportes a la vista (ver
        # `bloque_perfil_para_prompt`).
        "caracteristicas_sin_soportes": (
            "Auditoría con fuerte componente clínico, que revisa la causal con detalle."
        ),
        "tactica_recomendada_sin_soportes": (
            "No tienes la historia clínica a la vista: cita la norma y la causal, "
            "y ofrece la historia clínica; nada de folios, médico tratante, "
            "diagnóstico ni hallazgos clínicos."
        ),
        "evitar_sin_soportes": (
            "Decir qué contiene la historia clínica o cualquier documento que no tienes a la vista."
        ),
    },
    "DISPENSARIO MEDICO": {
        "estilo": "institucional-militar",
        "caracteristicas": (
            "Entidad del Subsistema de Salud FF.MM. Auditoría rigurosa con "
            "base contractual. El Dec. 1795/2000 y Acuerdo 002/2001 son el "
            "marco del régimen: se citan por su nombre, sin número de artículo "
            "(no tienes su texto). No aplica T-760/2008."
        ),
        # 09-10-2026 (batería 71cab92a, C07): aquí iba el número del contrato
        # 440-DIGSA/DMBUG-2025, que venció el 30-07-2026 (y en la Policía el
        # 068-5-200004-26, vencido el 15-08-2026). La IA lo recibía con la
        # orden de citarlo aunque la ficha dijera que falta la fecha o que ese
        # día no había contrato. El contrato que rige lo pone la ficha por fecha.
        "tactica_recomendada": (
            "Si el BLOQUE 1 (DATOS DEL CASO) trae número de contrato, refiérelo; "
            "si no trae número de contrato o dice SIN CONTRATO, no nombres contrato. Dec. "
            "1795/2000, Acuerdo 002/2001 FF.MM. Tono formal institucional entre "
            "entidades estatales."
        ),
        "evitar": "Citar jurisprudencia de EPS (T-760/2008) — no aplica.",
        "cierre_preferido": "solicitud de conciliación interadministrativa",
    },
    "POLICIA NACIONAL": {
        # 14-10-2026 (batería b5dd0fd1, N10-C): «institucional-militar», con la
        # orden de adaptar el escrito al estilo, y N10-2 habló del «RÉGIMEN MILITAR».
        "estilo": "institucional-policial",
        "caracteristicas": (
            "Subsistema de Salud Policía Nacional. Similar a FF.MM. pero con "
            "particularidades: UVB y Resoluciones específicas (00011/2025)."
        ),
        "tactica_recomendada": (
            "Si el BLOQUE 1 (DATOS DEL CASO) trae número de contrato, refiérelo; "
            "si no trae número de contrato o dice SIN CONTRATO, no nombres contrato. Res. "
            "00011/2025, Ley 352/1997. Tono formal institucional."
        ),
        "evitar": "Confundir con normativa de EPS regulares.",
        "cierre_preferido": "solicitud conciliación interadministrativa",
    },
    "PPL": {
        "estilo": "régimen-especial",
        "caracteristicas": (
            "Población Privada de Libertad. Fondo administrado por "
            "Fiduprevisora. Cobertura integral por Ley 1709/2014 + la "
            "resolución del modelo de atención vigente a la fecha del servicio "
            "(Res. 1099/2026 desde junio de 2026; Res. 5159/2015 antes)."
        ),
        # 30-09-2026 (batería de prueba, B32): decía «Citar Ley 1709/2014 y Res.
        # 5159/2015» sin la fecha, al lado del bloque de régimen que dice que la
        # 5159 quedó derogada por la 1099 de 2026 desde junio de 2026.
        # 14-10-2026 (batería b5dd0fd1, CON-05): «Nombrar… como marco», no
        # «Citar»: del texto de esas normas el motor no tiene casi nada.
        "tactica_recomendada": (
            "Usar 'ENTIDAD PAGADORA' o 'FONDO' en vez de 'EPS'. Nombrar como "
            "marco del régimen la Ley 1709/2014 y la resolución del modelo de "
            "atención vigente a la fecha del servicio (Res. 1099/2026 desde junio "
            "de 2026; Res. 5159/2015 antes), sin atribuirles un contenido que no "
            "esté en este prompt."
        ),
        "evitar": "Decir 'EPS' o citar T-760/2008.",
        "cierre_preferido": "invitación a conciliación con el Fondo",
    },
    "FOMAG": {
        "estilo": "régimen-especial",
        "caracteristicas": (
            "Fondo Nacional de Prestaciones Sociales del Magisterio "
            "administrado por Fiduprevisora. Docentes oficiales."
        ),
        # 14-10-2026 (batería b5dd0fd1, CON-05): decía «Citar Ley 91/1989 y Dec.
        # 3752/2003». El motor no tiene el texto de ninguna de las dos, y obligada
        # a citarlas la IA les atribuyó la exención de autorización (N12-2, N12-3).
        "tactica_recomendada": (
            "Nombrar la Ley 91/1989 y el Dec. 3752/2003 como marco del régimen, sin "
            "atribuirles un contenido que no esté en este prompt. Referir al Patrimonio "
            "Autónomo FOMAG."
        ),
        "evitar": "Normativa de EPS regulares, tono confrontativo.",
        "cierre_preferido": "conciliación con el Patrimonio Autónomo",
    },
    "SALUD TOTAL": {
        "estilo": "administrativo-automatizado",
        "caracteristicas": (
            "Procesamiento automatizado de glosas (TXT pipe-separated). "
            "Observación IPS limitada a 500 caracteres. Revisión en volumen."
        ),
        "tactica_recomendada": (
            "Respuesta MUY concisa (≤500 chars), directa, cita 2-3 normas "
            "clave sin extenderse. Usar flujo Salud Total dedicado."
        ),
        "evitar": "Respuestas extensas, exceden límite y pueden ser rechazadas.",
        "cierre_preferido": "reconocimiento íntegro sin extenderse",
    },
    "SANITAS": {
        "estilo": "formal-regulatorio",
        "caracteristicas": (
            "Auditoría muy estricta con base normativa. Frecuentemente "
            "ratifican si no encuentran argumentación sólida."
        ),
        "tactica_recomendada": (
            "Múltiples normas citadas con texto literal, jurisprudencia "
            "aplicable, estructura impecable."
        ),
        "evitar": "Argumentos débiles o genéricos — suelen ratificar.",
        "cierre_preferido": "invitación formal a conciliación + reserva de derechos",
    },
}


def perfil_para_eps(eps: str) -> dict | None:
    """Retorna el perfil de una EPS/pagador, o None si no hay."""
    if not eps:
        return None
    eps_up = eps.upper().strip()
    for clave, perfil in PERFILES_EPS.items():
        if clave in eps_up:
            return {"nombre": clave, **perfil}
    return None


def bloque_perfil_para_prompt(eps: str, sin_soportes_a_la_vista: bool = False) -> str:
    """Retorna bloque formateado para inyectar al user prompt de la IA.

    `sin_soportes_a_la_vista` (14-10-2026, batería b5dd0fd1, SM-06): la IA no
    tiene el texto de ningún soporte. El perfil de NUEVA EPS pedía «anclaje en
    historia clínica» y el de COMPENSAR «cita de historia clínica con folios,
    médico tratante, CIE-10» y «EVITAR argumentos sin soporte clínico», en el
    mismo prompt que le prohíbe afirmar lo que no recibió (MG-02): N15-2 escribió
    «EL REGISTRO DE ATENCIÓN INDICA…». Esas dos entidades traen una versión sin
    soportes de lo que nombra la historia clínica (`*_sin_soportes`); las demás
    no la nombran y quedan igual. Es un dato: no se agrega ningún freno.
    """
    p = perfil_para_eps(eps)
    if not p:
        return ""

    def _campo(nombre: str) -> str:
        if sin_soportes_a_la_vista and p.get(f"{nombre}_sin_soportes"):
            return p[f"{nombre}_sin_soportes"]
        return p[nombre]

    return (
        f"\n[PERFIL DE ESTILO DE LA ENTIDAD PAGADORA — {p['nombre']}]\n"
        f"  • Estilo: {p['estilo']}\n"
        f"  • Características: {_campo('caracteristicas')}\n"
        f"  • Táctica recomendada: {_campo('tactica_recomendada')}\n"
        f"  • EVITAR: {_campo('evitar')}\n"
        f"  • Cierre preferido: {p['cierre_preferido']}\n"
        f"⚠ Adapta la respuesta al estilo de auditoría de esta entidad.\n"
    )
