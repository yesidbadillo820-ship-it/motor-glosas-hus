"""El resultado para Cartera: qué se revisó, qué se encontró, qué falta y qué sigue
(17-12-2026, Fase 1 del agente; sección 13 del prompt maestro).

Arma el `ResultadoAgente` de cada trabajo. El mensaje principal va en español claro; los
detalles técnicos, en campos aparte (`soportes`, `verificacion`, `pasos`). Siempre cierra
con la advertencia de la sección 13: «No se envió ni se radicó nada».

Desde la Fase 2 trae la procedencia (`procedencia.evaluar`: el estado y su porqué, punto
por punto en `criterios`) y los argumentos ordenados por fuerza (`argumentos.armar`).
`puede_radicar` es siempre False: el agente no radica.

La procedencia se dice como la ve el agente, nunca como una decisión: si la entidad parece
tener razón, el resumen lo dice y aclara que el agente no acepta nada (MG-25).
"""

from __future__ import annotations

from typing import Any, Optional

from app.services.agente.modelos import (
    Argumento,
    Falta,
    GlosaLeida,
    Plan,
    Procedencia,
    ResultadoAgente,
)

NADA_EXTERNO = "No se envió ni se radicó nada."

#: Qué sigue, según cómo terminó el trabajo.
SIGUIENTE = {
    "lista_para_revision": (
        "Revise el borrador en la Bandeja, pestaña «Para aprobar», y libérelo si está bien."
    ),
    "sin_respuesta": "Consiga lo que falta (abajo) y vuelva a preparar la glosa.",
    "datos_insuficientes": "Complete los datos de la glosa (abajo) y vuelva a prepararla.",
    "sin_soportes": "Busque los soportes de la factura en el servidor de radicación.",
    "soportes_no_disponibles": (
        "Espere a que el motor alcance el servidor de soportes y vuelva a intentarlo."
    ),
    "soportes_en_construccion": "Espere a que termine de armarse el índice y repita.",
    "cambio_durante_el_analisis": (
        "Mire el cambio que hizo la otra persona antes de volver a preparar la glosa."
    ),
    "error": "Revise el mensaje; si se repite, avise a quien mantiene el motor.",
}

#: La procedencia en palabras para Cartera.
QUE_DICE_LA_PROCEDENCIA = {
    "GLOSA_IMPROCEDENTE": "Para el agente la glosa es improcedente",
    "GLOSA_PROCEDENTE_PARCIAL": "Para el agente la entidad podría tener razón en una parte",
    "GLOSA_PROCEDENTE_TOTAL": "Para el agente la entidad podría tener razón",
    "FALTAN_SOPORTES": "Faltan soportes para decidir",
    "REQUIERE_REVISION_HUMANA": "La procedencia la tiene que juzgar el auditor",
    "DATOS_INSUFICIENTES": "Faltan datos de la glosa para examinarla",
}


def _pesos(valor: float) -> str:
    return "$ " + f"{float(valor or 0):,.0f}".replace(",", ".")


def _que_se_reviso(
    glosa: Optional[GlosaLeida], revision: Optional[dict], plan: Optional[Plan]
) -> str:
    partes = []
    if glosa is not None:
        causales = ", ".join(glosa.causales[:6]) or "sin código"
        partes.append(
            f"Se revisó la glosa {causales} de {glosa.entidad or 'la entidad'} por "
            f"{_pesos(glosa.valor_objetado)}."
        )
    if revision:
        total = int(revision.get("total") or 0)
        if revision.get("estado") == "listo":
            partes.append(
                f"La factura tiene {total} soporte(s) en el servidor de radicación."
                if total
                else "El índice no tiene soportes de la factura."
            )
        else:
            partes.append("No se pudieron revisar los soportes de la factura.")
    if plan is not None and plan.soportes_que_pide:
        from app.services.bandeja_glosas import nombre_del_tipo
        from app.services.catalogo_glosas import la_causal_tiene_su_soporte

        pide = " o ".join(nombre_del_tipo(t) for t in plan.soportes_que_pide)
        esta = la_causal_tiene_su_soporte(tuple(plan.soportes_que_pide), plan.soportes_presentes)
        partes.append(f"La causal se prueba con {pide}: " + ("está." if esta else "no está."))
    return " ".join(partes)


def _estado_del_borrador(estado: str, verificacion: dict) -> str:
    if estado != "lista_para_revision":
        return "No quedó borrador para revisar."
    if verificacion.get("bloqueos"):
        return (
            "El motor dejó el borrador en la bandeja de aprobación, pero NO SE PUEDE LIBERAR "
            f"TODAVÍA: {len(verificacion['bloqueos'])} cosa(s) por corregir (abajo)."
        )
    veredicto = verificacion.get("veredicto")
    if veredicto == "LISTO":
        return "El motor dejó el borrador en la bandeja de aprobación y lo calificó LISTO."
    if veredicto == "NO_LISTO":
        return (
            "El motor dejó el borrador en la bandeja de aprobación, pero lo calificó NO LISTO "
            f"({verificacion.get('motivos', 0)} motivo(s)): revíselo antes de liberarlo."
        )
    return "El motor dejó el borrador en la bandeja de aprobación sin calificarlo: revíselo."


def armar(
    *,
    trabajo_id: Optional[int],
    glosa_id: int,
    estado: str,
    mensaje: str,
    glosa: Optional[GlosaLeida] = None,
    plan: Optional[Plan] = None,
    revision: Optional[dict] = None,
    verificacion: Optional[dict] = None,
    faltan_del_motor: Optional[list[str]] = None,
    confianza: Optional[float] = None,
    riesgo: str = "",
    pasos: Optional[list[dict]] = None,
    procedencia: Optional[Procedencia] = None,
    argumentos: Optional[list[Argumento]] = None,
    citas_inventadas: Optional[list[dict]] = None,
) -> ResultadoAgente:
    verificacion = dict(verificacion or {})
    faltantes: list[Falta] = list(plan.faltantes) if plan is not None else []
    for falta in faltan_del_motor or []:
        faltantes.append(
            Falta(
                tipo="soporte",
                descripcion=str(falta)[:300],
                bloquea=estado != "lista_para_revision",
                donde_conseguirlo="Lo pidió el análisis del motor: búsquelo en los soportes.",
            )
        )
    texto_procedencia = ""
    if procedencia is not None:
        texto_procedencia = (
            f"{QUE_DICE_LA_PROCEDENCIA.get(procedencia.estado, procedencia.estado)}: "
            f"{procedencia.motivo}"
        )
    for bloqueo in verificacion.get("bloqueos") or []:
        faltantes.append(
            Falta(
                tipo="aclaracion",
                descripcion=str(bloqueo)[:300],
                bloquea=True,
                donde_conseguirlo="Corríjalo en «Corregir a mano» antes de liberar el borrador.",
            )
        )
    for advertencia in verificacion.get("advertencias") or []:
        faltantes.append(
            Falta(
                tipo="aclaracion",
                descripcion=str(advertencia)[:300],
                bloquea=False,
                donde_conseguirlo="Revíselo en el borrador antes de liberarlo.",
            )
        )
    for cita in citas_inventadas or []:
        faltantes.append(
            Falta(
                tipo="norma",
                descripcion=(
                    f"El borrador cita el artículo {cita.get('articulo')} de "
                    f"{cita.get('norma')}, que no existe."
                ),
                bloquea=False,
                donde_conseguirlo="Corríjalo en «Corregir a mano» antes de liberar el borrador.",
            )
        )
    resumen = " ".join(
        p
        for p in (
            _que_se_reviso(glosa, revision, plan),
            texto_procedencia,
            _estado_del_borrador(estado, verificacion),
            NADA_EXTERNO,
        )
        if p
    )
    soportes: dict[str, Any] = {}
    if revision:
        soportes = {
            "estado": revision.get("estado"),
            "total": revision.get("total"),
            "exigidos": revision.get("exigidos"),
            "tipos": list(revision.get("tipos") or []),
            "pide_la_causal": list(plan.soportes_que_pide) if plan is not None else [],
        }
    return ResultadoAgente(
        trabajo_id=trabajo_id,
        glosa_id=glosa_id,
        estado=estado,
        procedencia=procedencia.estado if procedencia is not None else None,
        veredicto=verificacion.get("veredicto"),
        confianza=confianza,
        riesgo=riesgo,
        resumen=resumen,
        argumentos=list(argumentos or []),
        criterios=[c.model_dump() for c in procedencia.criterios] if procedencia else [],
        faltantes=faltantes,
        soportes=soportes,
        verificacion={k: v for k, v in verificacion.items() if k != "citas"},
        borrador_listo=estado == "lista_para_revision" and not verificacion.get("bloqueos"),
        puede_radicar=False,
        siguiente_paso=SIGUIENTE.get(estado, SIGUIENTE["error"]),
        pasos=list(pasos or []),
        mensaje=(mensaje.rstrip() + " " + NADA_EXTERNO).strip(),
        cuestionario=cuestionario(faltantes),
    )


def cuestionario(faltantes: list[Falta]) -> list[dict]:
    """Lo que falta, como preguntas numeradas: primero lo que bloquea (sección 7.6,
    `preguntar_al_usuario`). Se contesta en `/agente/trabajos/{id}/responder-faltantes`."""
    ordenados = sorted(faltantes, key=lambda f: not f.bloquea)
    return [
        {
            "n": i,
            "pregunta": f.descripcion,
            "donde_conseguirlo": f.donde_conseguirlo,
            "bloquea": f.bloquea,
            "tipo": f.tipo,
        }
        for i, f in enumerate(ordenados, start=1)
    ]
