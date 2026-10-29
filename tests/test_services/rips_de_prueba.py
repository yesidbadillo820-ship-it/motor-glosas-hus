"""Un RIPS de mentira con la fecha del servicio, para las pruebas del motor.

29-10-2026 — P-45. Yesid, 28-10-2026: «¿la fecha de radicación vale como fecha del
servicio? no». Las pruebas que ponían la radicación para tener «la fecha del
servicio» ahora la ponen en el RIPS del expediente, que es de donde sale.
"""

from __future__ import annotations

from datetime import date, datetime, time
from types import SimpleNamespace


def rips_de(fecha):
    """El RIPS con esa fecha de ingreso, o None sin fecha."""
    if fecha is None or fecha == "":
        return None
    if isinstance(fecha, str):
        fecha = date.fromisoformat(fecha)
    if isinstance(fecha, datetime):
        fecha = fecha.date()
    momento = datetime.combine(fecha, time(8, 0))
    return SimpleNamespace(
        fecha_ingreso=momento,
        primera_fecha=momento,
        tipo_atencion="AMBULATORIO",
        archivo="RIPS_de_prueba.json",
    )
