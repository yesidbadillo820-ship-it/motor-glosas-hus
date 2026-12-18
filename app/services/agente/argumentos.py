"""La matriz de argumentos de la defensa (17-12-2026, Fase 2 del agente; sección 10 del
prompt maestro).

Solo argumentos defendibles, cada uno ligado a su evidencia (`evidencia_ids` son las
posiciones, desde 1, en la lista de evidencia del trabajo), con lo que diría el auditor
de la entidad y cómo se le responde. Se ordenan por fuerza, según la jerarquía de fuentes
de la sección 10.1: prueba documental y plazo, contrato, tarifa, norma vigente, y al final
el precedente, que solo refuerza.

Reglas antiargumento que se aplican aquí (sección 10.3):
- una norma derogada, suspendida o que ese día no regía no se usa (`fuentes`);
- un contrato de otra entidad o vencido no se usa (`malla_contractual.vigente`);
- el precedente nunca va solo: es de fuerza baja;
- nada propone aceptar: aceptar es decisión de una persona (MG-25).
"""

from __future__ import annotations

from typing import Optional

from app.services.agente.modelos import Argumento, Procedencia

_ORDEN = {"alta": 0, "media": 1, "baja": 2}


def _criterio(procedencia: Optional[Procedencia], nombre: str):
    if procedencia is None:
        return None
    return next((c for c in procedencia.criterios if c.criterio == nombre), None)


def armar(
    procedencia: Optional[Procedencia],
    *,
    normativa: Optional[dict] = None,
    ids: Optional[dict[str, list[int]]] = None,
    verificacion: Optional[dict] = None,
    familia: str = "",
) -> list[Argumento]:
    ids = ids or {}
    salida: list[Argumento] = []

    oportunidad = _criterio(procedencia, "oportunidad")
    if oportunidad is not None and oportunidad.resultado == "a_favor_hus":
        salida.append(
            Argumento(
                tesis="La glosa es extemporánea. " + oportunidad.detalle,
                eje="juridico",
                fuerza="alta",
                evidencia_ids=ids.get("oportunidad", []),
                riesgo="bajo",
                contraargumento_eps=(
                    "Dirá que la factura se radicó en otra fecha o que notificó la glosa antes."
                ),
                respuesta_al_contraargumento=(
                    "Las fechas salen del registro de radicación de la factura y de la "
                    "recepción de la glosa: anexe la constancia de radicación."
                ),
            )
        )

    tarifa = _criterio(procedencia, "tarifa")
    if tarifa is not None and tarifa.resultado == "a_favor_hus":
        salida.append(
            Argumento(
                tesis="Lo facturado es lo pactado. " + tarifa.detalle,
                eje="contractual",
                fuerza="alta",
                evidencia_ids=ids.get("tarifa", []),
                riesgo="bajo",
                contraargumento_eps="Aplicará otro manual tarifario o un descuento.",
                respuesta_al_contraargumento=(
                    "La tarifa sale del contrato o del anexo tarifario vigente; un descuento "
                    "que no está pactado no se puede aplicar unilateralmente."
                ),
            )
        )

    soporte = _criterio(procedencia, "soporte_documental")
    if soporte is not None and soporte.resultado == "a_favor_hus":
        citas = [c for c in (verificacion or {}).get("citas") or [] if c.get("hallado")]
        clinica = familia not in ("TA", "CO")
        salida.append(
            Argumento(
                tesis=(
                    "El soporte que pide la causal está radicado"
                    + (
                        f", y el escrito lo cita con página ({len(citas)} cita(s) halladas)."
                        if citas
                        else "."
                    )
                ),
                eje="clinico" if clinica else "tecnico",
                fuerza="alta" if citas else "media",
                evidencia_ids=ids.get("soporte_documental", []),
                riesgo="bajo" if citas else "medio",
                contraargumento_eps="Dirá que el soporte no prueba lo que se factura.",
                respuesta_al_contraargumento=(
                    "Citar la página exacta del soporte donde consta el servicio, la fecha y "
                    "quién lo hizo."
                ),
            )
        )

    contractual = _criterio(procedencia, "contractual")
    if contractual is not None and contractual.resultado == "a_favor_hus":
        salida.append(
            Argumento(
                tesis="Había contrato vigente con la entidad. " + contractual.detalle,
                eje="contractual",
                fuerza="media",
                evidencia_ids=ids.get("contractual", []),
                riesgo="medio",
                contraargumento_eps="Dirá que el servicio no está dentro del contrato.",
                respuesta_al_contraargumento=(
                    "Verificar el anexo del contrato y citar la cláusula que cubre el servicio."
                ),
            )
        )

    sirven = [n for n in (normativa or {}).get("normas") or [] if n.get("sirve")]
    for i, norma in enumerate(sirven[:3]):
        salida.append(
            Argumento(
                tesis=(
                    f"{norma['norma']} regía en la fecha de referencia "
                    f"({(normativa or {}).get('fecha') or 'sin fecha'}) y es de las que el "
                    f"motor asocia a la causal {familia or ''}."
                ).replace("  ", " "),
                eje="juridico",
                fuerza="media",
                evidencia_ids=ids.get("norma", [])[i : i + 1],
                riesgo="medio",
                contraargumento_eps="Dirá que la norma no aplica a este servicio.",
                respuesta_al_contraargumento=(
                    "Citar el artículo exacto y su texto, después de verificarlo en la "
                    "biblioteca de normas del motor."
                ),
            )
        )

    precedentes = _criterio(procedencia, "precedentes")
    if precedentes is not None and precedentes.resultado == "revisar":
        salida.append(
            Argumento(
                tesis=precedentes.detalle,
                eje="administrativo",
                fuerza="baja",
                evidencia_ids=ids.get("precedentes", []),
                riesgo="medio",
                contraargumento_eps="Dirá que cada glosa se decide por sus hechos.",
                respuesta_al_contraargumento="Es verdad: el precedente solo refuerza la defensa.",
            )
        )
    salida.sort(key=lambda a: _ORDEN[a.fuerza])
    return salida


# ─── Lo que recibe el redactor (Fase 7, 18-12-2026) ──────────────────────────────

#: Lo más largo del bloque que va al prompt del redactor: cada letra cuesta tokens.
TOPE_PARA_EL_REDACTOR = 2500

_ENCABEZADO_PARA_EL_REDACTOR = (
    "LO QUE EL AGENTE YA COMPROBÓ CON LAS FUENTES DEL MOTOR, del argumento más fuerte al "
    "más débil. Úselo y no lo contradiga; no agregue hechos que no estén aquí o en los "
    "soportes. El precedente solo refuerza: nunca va solo."
)


def para_el_redactor(lista: list[Argumento]) -> str:
    """El plan de la defensa para el prompt del redactor (sección 11 del prompt maestro:
    el prompt lleva «hechos probados… evidencia citada, plan de argumentos»).

    Son las tesis de `armar`, que salen de lo que el agente comprobó con las fuentes del
    motor (plazo, contrato, tarifa, soportes, normas vigentes, precedentes): fechas,
    contratos, valores y normas, sin datos del paciente. Se corta en renglones enteros si
    pasa del tope. Vacío si no hay ninguna: el redactor escribe como siempre."""
    renglones = [
        f"{i}. {' '.join(str(a.tesis or '').split())} (fuerza {a.fuerza})"
        for i, a in enumerate(lista or [], start=1)
        if str(a.tesis or "").strip()
    ]
    if not renglones:
        return ""
    texto = _ENCABEZADO_PARA_EL_REDACTOR
    for renglon in renglones:
        if len(texto) + 1 + len(renglon) > TOPE_PARA_EL_REDACTOR:
            break
        texto += "\n" + renglon
    return texto if texto != _ENCABEZADO_PARA_EL_REDACTOR else ""
