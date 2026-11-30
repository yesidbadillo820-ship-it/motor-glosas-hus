"""_sin_confirmar.py — Lo que un robot de respuesta no alcanzó a confirmar (A2, 27-11-2026).

POR QUÉ. El plan del fin de semana del 27-11-2026 (tarea A2) pide que ningún robot que
contesta glosas en un portal calle un error que decide si la glosa quedó radicada. Hasta
ese día, cada uno de los cuatro robots de respuesta tenía su manera de decir «bien» sin
que el portal lo hubiera dicho:

  - SIMED, `OK_SIN_DIALOGO`: se oprimió el botón verde y el portal no mostró mensaje.
    El radicador del SIMED la daba por RADICADA porque el estado llevaba «OK».
  - COOSALUD, `TERMINADA_SIN_CARTEL`: se oprimió «Sí, Terminar!» y no salió el cartel
    «¡Usted ha cerrado una cuenta!». El motor la contaba como éxito del lote.
  - DGH, `GRABADO_SIN_DIALOGO`: se oprimió GRABAR y nadie leyó «Registro grabado».
  - FOMAG (ratificadas): el renglón contaba como hecho aunque el ✓ no se hubiera
    oprimido, y la factura salía OK sin mirar si Horus guardó.

Y en SIMED y COOSALUD, si la sesión no volvía, el lote se cortaba sin decir nada: la
factura que iba y las que faltaban desaparecían del reporte.

LO QUE HAY AQUÍ (lo usan los cuatro):
  - NO_CONFIRMADA: el robot oprimió lo que guarda y el portal no dijo que quedó (o quedó
    sin algo que debía llevar, como los soportes). Nunca cuenta como enviada: se mira en
    el portal antes de volver a correrla.
  - SIN_INTENTAR: el lote se cortó antes de llegar a esa factura. No se envió nada: se
    puede volver a correr. Es el mismo nombre que ya usa el robot de las notas del SIMED
    (`cargar_soportes_simed.py`, 23-11-2026).
  - aviso_radicacion(): la línea `[RADICACION] factura X: no se pudo <paso>: <error>`.
  - resumen_sin_confirmar(): al final del lote, cuántas quedaron sin confirmar y cuáles.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping

NO_CONFIRMADA = "NO_CONFIRMADA"
SIN_INTENTAR = "SIN_INTENTAR"

#: Cuántas facturas se nombran en el resumen; el reporte CSV las tiene todas.
_CUANTAS_SE_NOMBRAN = 20


def aviso_radicacion(logger: logging.Logger, factura: str, paso: str, error: object) -> str:
    """Deja en el registro del robot el paso que no se pudo, con la factura y el error."""
    texto = f"[RADICACION] factura {factura}: no se pudo {paso}: {error}"
    logger.warning(texto)
    return texto


def _nombres(facturas: list[str]) -> str:
    nombres = ", ".join(facturas[:_CUANTAS_SE_NOMBRAN])
    return nombres + (" …" if len(facturas) > _CUANTAS_SE_NOMBRAN else "")


def resumen_sin_confirmar(resultados: Iterable[Mapping], logger: logging.Logger) -> int:
    """Al final del lote: las que quedaron sin confirmar y las que no se intentaron.

    Cada resultado es un dict con «factura» y «estado», como el renglón del reporte.
    Devuelve cuántas quedaron sin confirmar.
    """
    filas = list(resultados)
    sin_confirmar = [str(r.get("factura", "")) for r in filas if r.get("estado") == NO_CONFIRMADA]
    sin_intentar = [str(r.get("factura", "")) for r in filas if r.get("estado") == SIN_INTENTAR]
    if sin_confirmar:
        logger.warning(
            f"⚠ Sin confirmar en el portal: {len(sin_confirmar)}. No las dé por enviadas: "
            f"mírelas en el portal antes de volver a correrlas. {_nombres(sin_confirmar)}"
        )
    else:
        logger.info("Sin confirmar en el portal: 0.")
    if sin_intentar:
        logger.warning(
            f"⚠ Sin intentar (el lote se cortó antes): {len(sin_intentar)}. No se envió "
            f"nada de ellas: se pueden volver a correr. {_nombres(sin_intentar)}"
        )
    return len(sin_confirmar)
