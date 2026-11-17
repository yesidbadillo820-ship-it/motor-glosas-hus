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
