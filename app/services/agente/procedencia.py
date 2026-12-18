"""¿La glosa es procedente o improcedente, y por qué? (17-12-2026, Fase 2 del agente;
sección 9 del prompt maestro).

Un examen determinista, punto por punto, con lo que leyeron las herramientas. No llama a
la IA y no decide nada: dice qué encontró y para quién juega cada punto. Aceptar una
glosa, del todo o en parte, es decisión de una persona (MG-25: «NADA SE ACEPTA A MENOS
QUE YO LE DE AL MOTOR QUE SE ACEPTA»). Por eso este módulo nunca dice «procedente
total»: cuando las pruebas le dan la razón a la entidad, lo dice como algo que hay que
revisar, con la cifra, y lo deja en manos del auditor.

El orden de los desenlaces, del más fuerte al más débil:

1. Faltan los datos mínimos → DATOS_INSUFICIENTES (lo dijo el planificador).
2. La glosa llegó tarde (y no es de una aseguradora, MG-30) → GLOSA_IMPROCEDENTE: la
   entidad perdió la oportunidad de glosar.
3. Glosa de tarifa y lo facturado coincide con lo pactado → GLOSA_IMPROCEDENTE.
4. Glosa de tarifa y lo facturado NO coincide → GLOSA_PROCEDENTE_PARCIAL, para revisar:
   la entidad podría tener razón en la diferencia. No se propone aceptar.
5. La causal pide un soporte que el índice no tiene (y la familia se prueba con la
   historia, no con el contrato) → FALTAN_SOPORTES.
6. Lo demás (pertinencia clínica, cobertura, autorizaciones…) → REQUIERE_REVISION_HUMANA:
   no hay una prueba determinista que lo resuelva, y el agente no la inventa.
"""

from __future__ import annotations

from typing import Optional

from app.services.agente.modelos import CriterioProcedencia, GlosaLeida, Plan, Procedencia


def _pesos(valor) -> str:
    try:
        return "$ " + f"{float(valor or 0):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return "—"


def _oportunidad(oportunidad: Optional[dict]) -> CriterioProcedencia:
    o = oportunidad or {}
    estado = o.get("estado")
    if estado == "extemporanea":
        return CriterioProcedencia(
            criterio="oportunidad",
            resultado="a_favor_hus",
            detalle=(
                f"La glosa llegó {o.get('dias_habiles')} días hábiles después de la radicación "
                f"de la factura ({o.get('radicacion')} → {o.get('recepcion')}); el límite es "
                f"{o.get('limite')}: es extemporánea."
            ),
        )
    if estado == "en_terminos":
        return CriterioProcedencia(
            criterio="oportunidad",
            resultado="a_favor_eps",
            detalle=(
                f"La glosa llegó a los {o.get('dias_habiles')} días hábiles, dentro del límite "
                f"de {o.get('limite')}."
            ),
        )
    if estado == "no_aplica":
        return CriterioProcedencia(
            criterio="oportunidad",
            resultado="no_aplica",
            detalle="Es de una aseguradora o una ARL: no se le alega extemporaneidad (MG-30).",
        )
    if estado == "fechas_al_reves":
        return CriterioProcedencia(
            criterio="oportunidad",
            resultado="revisar",
            detalle=(
                "La recepción de la glosa es anterior a la radicación de la factura: una de "
                "las dos fechas está mal."
            ),
        )
    faltan = ", ".join(o.get("faltan") or []) or "las fechas"
    return CriterioProcedencia(
        criterio="oportunidad",
        resultado="sin_dato",
        detalle=f"No se puede medir el plazo: falta {faltan}.",
    )


def _contractual(contrato: Optional[dict]) -> CriterioProcedencia:
    c = contrato or {}
    if c.get("estado") == "vigente":
        return CriterioProcedencia(
            criterio="contractual",
            resultado="a_favor_hus",
            detalle=(
                f"El contrato {c.get('numero') or '(sin número en la malla)'} con "
                f"{c.get('pagador')} regía el {c.get('fecha')} ({c.get('fecha_de')}); tarifa: "
                f"{c.get('tarifa') or 'sin dato'}."
            ),
        )
    if c.get("estado") == "sin_contrato":
        return CriterioProcedencia(
            criterio="contractual",
            resultado="revisar",
            detalle=(
                f"La malla no tiene contrato con {c.get('pagador')} vigente el {c.get('fecha')} "
                f"({c.get('fecha_de')}): la defensa va con la norma (SOAT, plan de beneficios), "
                "no con cláusulas."
            ),
        )
    return CriterioProcedencia(
        criterio="contractual",
        resultado="sin_dato",
        detalle="Sin fecha de referencia no se puede saber qué contrato regía.",
    )


def _tarifa(tarifa: Optional[dict]) -> CriterioProcedencia:
    t = tarifa or {}
    estado = t.get("estado")
    if estado == "no_aplica":
        return CriterioProcedencia(
            criterio="tarifa", resultado="no_aplica", detalle="No es una glosa de tarifa."
        )
    if estado == "encontrada" and t.get("accion") == "DEFENDER_TOTAL":
        return CriterioProcedencia(
            criterio="tarifa",
            resultado="a_favor_hus",
            detalle=(
                f"Lo facturado ({_pesos(t.get('valor_facturado'))}) corresponde a lo pactado "
                f"({_pesos(t.get('valor_pactado'))})."
            ),
        )
    if estado == "encontrada":
        return CriterioProcedencia(
            criterio="tarifa",
            resultado="revisar",
            detalle=(
                f"Lo facturado ({_pesos(t.get('valor_facturado'))}) no coincide con lo pactado "
                f"({_pesos(t.get('valor_pactado'))}). {t.get('razon') or ''}"
            ).strip(),
        )
    return CriterioProcedencia(
        criterio="tarifa",
        resultado="sin_dato",
        detalle="El motor no tiene la tarifa pactada ni la oficial de este servicio.",
    )


def _soporte(glosa: GlosaLeida, plan: Optional[Plan]) -> CriterioProcedencia:
    from app.services.catalogo_glosas import la_causal_tiene_su_soporte

    if plan is None or not plan.soportes_que_pide:
        return CriterioProcedencia(
            criterio="soporte_documental",
            resultado="no_aplica",
            detalle="La causal no pide un soporte que el índice sepa reconocer.",
        )
    if la_causal_tiene_su_soporte(tuple(plan.soportes_que_pide), plan.soportes_presentes):
        return CriterioProcedencia(
            criterio="soporte_documental",
            resultado="a_favor_hus",
            detalle="El soporte que pide la causal está en el servidor de radicación.",
        )
    return CriterioProcedencia(
        criterio="soporte_documental",
        resultado="a_favor_eps",
        detalle="El soporte que pide la causal no está en el índice de la factura.",
    )


def _precedentes(precedente: Optional[dict]) -> CriterioProcedencia:
    p = precedente or {}
    total = int(p.get("total") or 0)
    if not total:
        return CriterioProcedencia(
            criterio="precedentes",
            resultado="sin_dato",
            detalle="No hay decisiones anteriores de la entidad en glosas de esta familia.",
        )
    decisiones = ", ".join(
        f"{n} {d.lower()}" for d, n in sorted((p.get("decisiones") or {}).items())
    )
    return CriterioProcedencia(
        criterio="precedentes",
        resultado="revisar",
        detalle=(
            f"La entidad ya decidió {total} glosa(s) de la familia {p.get('familia')}: "
            f"{decisiones}. Solo como apoyo: cada caso tiene sus hechos."
        ),
    )


def evaluar(
    glosa: GlosaLeida,
    plan: Optional[Plan],
    *,
    oportunidad: Optional[dict] = None,
    contrato: Optional[dict] = None,
    tarifa: Optional[dict] = None,
    precedente: Optional[dict] = None,
) -> Procedencia:
    """El veredicto de procedencia con sus criterios. Ver el orden en la cabecera."""
    from app.services.catalogo_glosas import FAMILIAS_SIN_PRUEBA_CLINICA

    criterios = [
        _oportunidad(oportunidad),
        _contractual(contrato),
        _tarifa(tarifa),
        _soporte(glosa, plan),
        _precedentes(precedente),
    ]
    por_criterio = {c.criterio: c for c in criterios}

    if plan is not None and not plan.datos_suficientes:
        return Procedencia(
            estado="DATOS_INSUFICIENTES",
            motivo="A la glosa le faltan datos mínimos para examinarla.",
            criterios=criterios,
        )
    if por_criterio["oportunidad"].resultado == "a_favor_hus":
        return Procedencia(
            estado="GLOSA_IMPROCEDENTE",
            motivo="La glosa es extemporánea: " + por_criterio["oportunidad"].detalle,
            criterios=criterios,
        )
    if por_criterio["tarifa"].resultado == "a_favor_hus":
        return Procedencia(
            estado="GLOSA_IMPROCEDENTE",
            motivo="Lo facturado es lo pactado: " + por_criterio["tarifa"].detalle,
            criterios=criterios,
        )
    if por_criterio["tarifa"].resultado == "revisar":
        return Procedencia(
            estado="GLOSA_PROCEDENTE_PARCIAL",
            motivo=(
                "La entidad podría tener razón en la diferencia de tarifa: "
                + por_criterio["tarifa"].detalle
                + " El agente no acepta nada: decídalo usted (MG-25)."
            ),
            criterios=criterios,
        )
    if (
        por_criterio["soporte_documental"].resultado == "a_favor_eps"
        and glosa.familia not in FAMILIAS_SIN_PRUEBA_CLINICA
    ):
        return Procedencia(
            estado="FALTAN_SOPORTES",
            motivo=por_criterio["soporte_documental"].detalle
            + " Sin él no se puede probar lo que la entidad objeta.",
            criterios=criterios,
        )
    return Procedencia(
        estado="REQUIERE_REVISION_HUMANA",
        motivo=(
            "No hay una prueba determinista que resuelva la glosa (pertinencia, cobertura o "
            "autorización se juzgan con la historia y el criterio del auditor)."
        ),
        criterios=criterios,
    )
