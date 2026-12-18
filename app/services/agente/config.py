"""El modo del agente y sus límites (secciones 3 y 20 del prompt maestro, 17-12-2026).

`AGENTE_MODO` (variable de entorno):
- `piloto`: el comportamiento del piloto de bandeja;
- `asistido` (por defecto): hace el análisis, la verificación y la preparación, pero
  nunca ejecuta una radicación;
- `completo`: además puede radicar, solo con una aprobación humana válida (Fase 4).

Desde la Fase 4 el modo cuenta en un solo sitio: `app/services/agente/radicacion.py`.
Solo en `completo`, y con una aprobación de radicar vigente, el agente le pide el robot al
PC por el mismo camino del botón «🤖 Radicar» de «Marcar radicada» (el libro de
radicación con sus escudos y su clave única). En `piloto` y `asistido` contesta «no
disponible» y dice el paso a mano. El modo queda anotado en cada trabajo.
"""

from __future__ import annotations

import os
from datetime import timedelta

MODOS = ("piloto", "asistido", "completo")
MODO_POR_DEFECTO = "asistido"

#: Un trabajo que sigue activo después de esto quedó a medias (el motor se reinició o
#: se cortó): la próxima reclamación de esa glosa lo cierra como ERROR. El análisis
#: con IA real tarda minutos; con 45 no se le corta uno vivo.
MINUTOS_DE_UN_TRABAJO = 45

#: Lo más largo que guarda la bitácora del piloto en `soportes_analizados`.
TOPE_BITACORA = 4000
#: Lo más largo de la nota del flujo (`historial.nota_workflow`, String(500)).
TOPE_NOTA = 500
#: Cuántas glosas de la bandeja mira el agente para escoger la siguiente.
CANDIDATAS = 80

#: Lo más que corre un trabajo: pasos (herramientas) por trabajo (sección 3.12 del prompt
#: maestro: «un número máximo de pasos»). El flujo de la Fase 2 usa trece; el resto es
#: margen para los reintentos de las lecturas.
TOPE_PASOS = 20

#: Cuántas horas espera «siguiente» para volver a tomar una glosa que terminó sin escrito
#: real o sin soportes en el índice. Lo propuso Claude: como el agente ya no deja nada en
#: la glosa cuando el motor no escribe (A1), sin esta espera «siguiente» la volvería a
#: tomar de primera y gastaría IA en la misma glosa una y otra vez. Pedirla por su número
#: (`/agente/bandeja/preparar/{id}`) no espera.
HORAS_DE_ESPERA = 24

#: Cuántos minutos sirve el token de una aprobación (sección 5.5 del prompt maestro: «expira
#: en pocos minutos»). Lo propuso Claude: diez alcanzan para aprobar y usar en la misma
#: pantalla; si vence, se vuelve a aprobar, con el escrito a la vista.
MINUTOS_DE_UNA_APROBACION = 10


def modo() -> str:
    """El modo del agente: el de `AGENTE_MODO` si es uno de los tres, si no el de
    siempre (`asistido`)."""
    valor = (os.getenv("AGENTE_MODO") or "").strip().lower()
    return valor if valor in MODOS else MODO_POR_DEFECTO


def vence_un_trabajo() -> timedelta:
    """Cuánto puede durar un trabajo activo antes de darlo por caído."""
    return timedelta(minutes=MINUTOS_DE_UN_TRABAJO)


def vence_una_aprobacion() -> timedelta:
    """Cuánto sirve el token de una aprobación."""
    return timedelta(minutes=MINUTOS_DE_UNA_APROBACION)


def espera() -> timedelta:
    """Cuánto espera «siguiente» antes de volver a tomar una glosa que quedó esperando
    datos (sin escrito real o sin soportes)."""
    return timedelta(hours=HORAS_DE_ESPERA)
