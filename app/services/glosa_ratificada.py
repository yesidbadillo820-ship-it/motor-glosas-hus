"""Con qué etapa se rehace el escrito de una glosa guardada (P-221, 17-11-2026).

RECORRIDO PASO A PASO, paso 8. Yesid, 13-11-2026: «si llega de nuevo se arma la
respuesta de ratificacion». Al recorrer la cadena con una factura de prueba se
vio que no pasaba: la glosa ratificada queda con su texto fijo («se mantiene la
respuesta… se solicita conciliación»), pero si el gestor la abría en «Analizar»
y oprimía la flecha, el motor la rehacía con la etapa que tenía guardada,
«RESPUESTA A GLOSA», y el texto de ratificada se cambiaba por una defensa de
respuesta inicial. La importación de recepción guarda esa etapa en todas las
glosas, también en las que llegan por la hoja de ratificadas.

Yesid, 17-11-2026: «dale, arregle lo de P-221».

La regla, en un solo sitio, para «Re-analizar», para el lote y para lo que la
pantalla muestra antes de oprimir la flecha: una glosa que la entidad ratificó
se rehace como RATIFICACIÓN. Con eso el motor aplica lo que el área ya tenía
decidido para las ratificadas: su texto fijo y, con las aseguradoras, el
análisis del motivo (25-08-2026).

Cuándo se sabe que la entidad la ratificó. Con cualquiera de estos datos, que
son los que el motor ya guarda:
- el estado de la glosa es RATIFICADA;
- la entidad dejó ese veredicto (`decision_eps`);
- la glosa entró, o pasó, por la hoja de ratificadas (`etapa_recepcion`). Es
  el dato que no cambia: cuando el gestor la marca respondida el estado pasa a
  RESPONDIDA, y sigue siendo la respuesta a una ratificación.

No cambia nada guardado: solo dice con qué etapa se le pide el escrito al
motor. Así vale también para las glosas ratificadas de antes de este arreglo.
"""

from __future__ import annotations

#: El valor del botón «Ratificación» de «Analizar glosa».
RATIFICACION = "RATIFICACION"

_RATIFICADA = "RATIFICADA"
#: Dónde anota el motor que la entidad ratificó la glosa.
_DONDE_SE_ANOTA = ("estado", "decision_eps", "etapa_recepcion")


def es_ratificada(glosa) -> bool:
    """¿El motor tiene anotado que la entidad ratificó esta glosa?"""
    return any(
        (getattr(glosa, campo, None) or "").strip().upper() == _RATIFICADA
        for campo in _DONDE_SE_ANOTA
    )


def la_recepcion_es_de_la_ratificacion(glosa) -> bool:
    """¿La fecha de recepción guardada es la de la ratificación?

    Sí, cuando la glosa entró o pasó por la hoja de ratificadas: esa fila
    cambia la recepción y el documento del DGH por los de la ratificación."""
    return (getattr(glosa, "etapa_recepcion", None) or "").strip().upper() == _RATIFICADA


def radicacion_para_el_plazo(glosa):
    """La fecha de radicación de la factura que mide el plazo de la glosa, o None.

    MC-24 (18-11-2026). Yesid, sobre qué se conserva de la primera respuesta
    cuando la glosa llega ratificada: «todo porque es lo que se va a llevar a
    conciliar». Desde ese día la fecha en que se radicó la factura ya no se
    borra de la glosa. La de recepción sí cambia: pasa a ser la de la
    ratificación.

    Contar los días hábiles entre esas dos mide lo que tardó la ratificación,
    no lo que tardó la entidad en glosar. El 17-11-2026 se probó: una glosa
    que llegó a los 7 días daba 36, y el escrito salía con RE9502 («aceptación
    tácita»). Por eso la fecha se guarda y se muestra, pero no entra a la
    cuenta del plazo: quien arma un análisis desde la glosa guardada la pide
    aquí y recibe None, lo mismo que recibía cuando la fecha se borraba.

    La glosa que alguien marcó ratificada a mano conserva su recepción
    inicial: sus dos fechas sí miden el plazo, y se devuelven como siempre."""
    if la_recepcion_es_de_la_ratificacion(glosa):
        return None
    return getattr(glosa, "fecha_radicacion_factura", None)


def etapa_para_rehacer(
    glosa, por_defecto: str = "RESPUESTA", *, solo_diagnostico: bool = False
) -> str:
    """La etapa que se le pasa al motor para rehacer el escrito de la glosa.

    La guardada, salvo cuando la entidad ya la ratificó: entonces
    RATIFICACIÓN. Si la guardada ya dice que es una ratificación, se deja
    como está escrita.

    `solo_diagnostico` es el modo «Auditoría previa» del panel «Reanalizar»:
    un análisis interno, no una respuesta. Va con la etapa guardada, igual que
    antes de P-221. Con la de ratificación el motor pondría el texto fijo de
    ratificada bajo el título «Diagnóstico neutral», y el gestor se quedaría
    sin diagnóstico (revisión en contra del 17-11-2026; lo propuso Claude)."""
    guardada = (getattr(glosa, "etapa", None) or "").strip()
    if solo_diagnostico or "RATIF" in guardada.upper():
        return guardada or por_defecto
    if es_ratificada(glosa):
        return RATIFICACION
    return guardada or por_defecto
