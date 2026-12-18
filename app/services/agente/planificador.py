"""El plan del trabajo, sin IA (17-12-2026, Fase 1 del agente; secciones 3.10 y 8 del
prompt maestro: «primero lo determinista, después la IA»).

Dos partes, porque los soportes se revisan después de entender la glosa:

1. `armar_plan(glosa, factura, motivo)`: la familia de la causal, los pasos que se van a
   correr y los datos mínimos. Sin código de causal, sin el texto de la entidad o con la
   glosa en $ 0, el plan dice `datos_suficientes = False`: el orquestador no llama a la
   IA y el trabajo queda esperando datos (Etapa 1 de la sección 8).
2. `con_los_soportes(plan, revision)`: qué soporte pide cada causal
   (`catalogo_glosas.soportes_que_pide`), cuáles están en el índice y cuáles no. Lo que
   falta va como faltante que avisa y no bloquea: en la Fase 1 el motor sigue y su
   veredicto dice si el escrito quedó sin prueba (bloquear por soporte es de la Fase 3,
   con el cuestionario de faltantes). Lo que la causal pide y el índice no sabe
   reconocer (`soporte_que_el_motor_no_ve`) se dice tal cual: el auditor lo busca.
"""

from __future__ import annotations

from app.services.agente.modelos import (
    Falta,
    FacturaLeida,
    GlosaLeida,
    MotivoEps,
    PasoPlan,
    Plan,
)

#: Los pasos del flujo de la Fase 1, en orden, con su motivo para Cartera.
PASOS = (
    ("leer_glosa", "Saber qué objeta la entidad, por cuánto y en qué estado está la glosa."),
    ("leer_factura", "Ver los servicios glosados y lo que el motor no tiene de la factura."),
    ("analizar_motivo_eps", "Separar lo que alega la entidad: motivo, normas y soportes."),
    ("revisar_soportes", "Ver si el índice de soportes está listo y qué tiene la factura."),
    ("revisar_oportunidad", "Medir el plazo de la glosa (días hábiles desde la radicación)."),
    ("buscar_contrato", "Ver qué contrato regía para esa entidad en esa fecha."),
    ("buscar_tarifa", "En una glosa de tarifa, comparar lo facturado con lo pactado."),
    ("buscar_normativa", "Las normas de la causal que regían ese día (no las derogadas)."),
    ("buscar_precedente", "Qué decidió la entidad en glosas parecidas (solo de apoyo)."),
    ("redactar_dictamen", "Escribir el borrador con el análisis completo del motor."),
    ("validar_dictamen", "Calificar el borrador: veredicto, citas y lista de chequeo."),
    ("verificar_citas", "Buscar en el borrador artículos que no existen."),
    ("guardar_borrador", "Dejar el borrador en la bandeja de aprobación, sin pisar a nadie."),
)

_DONDE_LA_GLOSA = (
    "El oficio o el Excel de glosas de la entidad: cárguelo en «Subir Excel» o complete la "
    "ficha de la glosa en la Bandeja."
)


def armar_plan(glosa: GlosaLeida, factura: FacturaLeida, motivo: MotivoEps) -> Plan:
    faltantes: list[Falta] = []
    if not glosa.causales:
        faltantes.append(
            Falta(
                tipo="dato",
                descripcion=(
                    "La glosa no tiene código de causal, ni ella ni sus conceptos: no se "
                    "sabe qué se está objetando."
                ),
                bloquea=True,
                donde_conseguirlo=_DONDE_LA_GLOSA,
            )
        )
    if not glosa.tiene_texto_de_la_glosa:
        faltantes.append(
            Falta(
                tipo="dato",
                descripcion=(
                    "La glosa no trae el texto de la entidad (ni en la glosa ni en sus "
                    "conceptos): sin él no se puede contestar lo que alega."
                ),
                bloquea=True,
                donde_conseguirlo=_DONDE_LA_GLOSA,
            )
        )
    # Una devolución (DE) objeta la factura entera: su valor puede no venir en la glosa.
    if (
        glosa.valor_objetado <= 0
        and factura.total_objetado_conceptos <= 0
        and glosa.familia != "DE"
    ):
        faltantes.append(
            Falta(
                tipo="dato",
                descripcion="La glosa está en $ 0: no dice cuánto objeta la entidad.",
                bloquea=True,
                donde_conseguirlo=_DONDE_LA_GLOSA,
            )
        )
    return Plan(
        familia=glosa.familia,
        causales=list(glosa.causales),
        pasos=[PasoPlan(herramienta=h, motivo=m) for h, m in PASOS],
        faltantes=faltantes,
        datos_suficientes=not any(f.bloquea for f in faltantes),
    )


def con_los_soportes(plan: Plan, revision: dict) -> Plan:
    """El plan con lo que pide cada causal y lo que el índice tiene de la factura."""
    from app.services import catalogo_glosas
    from app.services.bandeja_glosas import nombre_del_tipo

    presentes = [str(t) for t in (revision.get("tipos") or [])]
    pide: list[str] = []
    no_ve: list[str] = []
    for causal in plan.causales:
        for tipo in catalogo_glosas.soportes_que_pide(causal) or ():
            if tipo not in pide:
                pide.append(tipo)
        for documento in catalogo_glosas.soporte_que_el_motor_no_ve(causal) or ():
            if documento not in no_ve:
                no_ve.append(documento)
    faltantes = list(plan.faltantes)
    # Basta uno de los que sirven para la causal (`la_causal_tiene_su_soporte`).
    if pide and not catalogo_glosas.la_causal_tiene_su_soporte(tuple(pide), presentes):
        faltantes.append(
            Falta(
                tipo="soporte",
                descripcion=(
                    "La causal se prueba con "
                    + " o ".join(nombre_del_tipo(t) for t in pide)
                    + ", y el índice no tiene ninguno de esta factura."
                ),
                bloquea=False,
                donde_conseguirlo=(
                    "La carpeta de la factura en el servidor de radicación; si no está, el "
                    "área que la tenga (historias clínicas, facturación)."
                ),
            )
        )
    for documento in no_ve:
        faltantes.append(
            Falta(
                tipo="soporte",
                descripcion=(
                    f"La causal pide {documento}, y el motor no sabe reconocer ese documento "
                    "en el índice: revíselo usted."
                ),
                bloquea=False,
                donde_conseguirlo="El área que lo tenga (compras, contratación o radicación).",
            )
        )
    return plan.model_copy(
        update={
            "soportes_que_pide": pide,
            "soportes_presentes": presentes,
            "faltantes": faltantes,
        }
    )
