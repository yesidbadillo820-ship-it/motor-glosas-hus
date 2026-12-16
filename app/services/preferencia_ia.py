"""Lo que se escoge para UN análisis: «Automático», «Pensar a fondo» o «IA de pago», y el modelo.

Yesid, 19-10-2026: «P-77 - si» (MP-06). La pregunta era si se puede escoger
otro modelo o pedir que la IA «piense a fondo», sabiendo que cuesta más cupo.

Quién escoge qué lo propuso Claude, para no chocar con la regla del 06-10 (el
proveedor y el modelo solo los ve el administrador):

- cualquier gestor: «Automático» (lo de siempre) o «Pensar a fondo»;
- solo el SUPER_ADMIN: además, el modelo de la cadena de Groq. Lo escogido
  va PRIMERO y el resto de la cadena queda detrás, para que un 429 tenga
  respaldo.

«Pensar a fondo» le pide a gpt-oss que razone más (`reasoning_effort: high`)
en la llamada principal y en su reintento. No escala el caso a Claude: si Groq
falla, el respaldo es el mismo de «Automático». Desde el 09-12-2026 (P-85, G-73:
«No entra de respaldo: la IA de pago solo en el caso complejo») Claude no entra
de respaldo en ninguno de los dos (`GlosaService._llamar_ia`). En un caso
complejo, que escribe Claude primero, no cambia nada ni la clave de la caché.

«IA de pago» (17-11-2026). Yesid, con 15 facturas reales del libro del día: «PASA
ESTAS 15 POR LA IA DE PAGO PARA QUE SU RESPUESTA SEA MAS CERTERA». El motor ya
manda a Claude los casos complejos; a los demás no había cómo mandarlos. Con este
modo el administrador pide, para ESE análisis, que escriba Claude aunque el caso
no sea complejo: va por el mismo camino del caso complejo (`_modelo_override` en
`glosa_service`), así que hereda su respaldo y su caché. Lo escoge solo el
administrador, porque es plata (regla del 06-10, G-24), y la pantalla dice el
costo antes. No cambia lo que no usa IA: una extemporánea o una ratificada siguen
con su texto fijo, sin costo.

Va en `ContextVar` y no en el servicio: los lotes usan un solo `GlosaService`
para varias glosas, y guardarlo en `self` las mezclaba (ya pasó con los
subconceptos). `asyncio.create_task` y `asyncio.to_thread` copian el contexto.
"""

from __future__ import annotations

from contextvars import ContextVar
from typing import Iterable, Optional

AUTOMATICO = "automatico"
PROFUNDO = "profundo"
PAGO = "pago"
MODOS = (AUTOMATICO, PROFUNDO, PAGO)

_modo_ia: ContextVar[str] = ContextVar("modo_ia", default=AUTOMATICO)
_modelo_groq: ContextVar[str] = ContextVar("modelo_groq", default="")


def fijar(
    modo: Optional[str],
    modelo: Optional[str],
    *,
    es_admin: bool,
    cadena: Iterable[str],
) -> tuple[str, str]:
    """Deja fijado lo escogido para este análisis y lo devuelve ya validado.

    Un modo desconocido es «Automático». Un modelo solo se respeta si lo pide
    el administrador y está en la cadena vigente (no retirado, no apagado); si
    no, se ignora y manda la cadena de siempre. «IA de pago» también es solo
    del administrador: pedida por otro, queda en «Automático».
    """
    m = (modo or "").strip().lower()
    if m not in MODOS:
        m = AUTOMATICO
    if m == PAGO and not es_admin:
        m = AUTOMATICO
    mod = (modelo or "").strip()
    cadena = list(cadena or ())
    if not es_admin or mod not in cadena:
        mod = ""
    # Escoger el que ya va primero es lo de siempre: no cambia el orden y no
    # debe cambiar la clave de la caché (revisión del 19-10).
    if cadena and mod == cadena[0]:
        mod = ""
    _modo_ia.set(m)
    _modelo_groq.set(mod)
    return m, mod


def pensar_a_fondo() -> bool:
    return _modo_ia.get() == PROFUNDO


def ia_de_pago() -> bool:
    """El administrador pidió que este análisis lo escriba la IA de pago."""
    return _modo_ia.get() == PAGO


def modelo_escogido() -> str:
    return _modelo_groq.get()


def ordenar_cadena(cadena: list[str]) -> list[str]:
    """La cadena con el modelo escogido primero (sin quitar ninguno)."""
    escogido = modelo_escogido()
    if not escogido or escogido not in cadena:
        return list(cadena)
    return [escogido] + [m for m in cadena if m != escogido]


def para_la_clave() -> str:
    """Lo que distingue la caché de la IA. Vacío en lo de siempre, para que la
    caché que ya existe siga sirviendo."""
    partes = []
    if pensar_a_fondo():
        partes.append(PROFUNDO)
    if ia_de_pago():
        partes.append(PAGO)
    if modelo_escogido():
        partes.append("m=" + modelo_escogido())
    return ("|" + "|".join(partes)) if partes else ""
