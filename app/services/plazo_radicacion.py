"""El plazo para radicar una factura de la Pre-auditoría: 22 días hábiles.

22-09-2026, pedido de Yesid para el Excel del consolidado: «que salga si ya a
estas facturas se les venció los 22 días hábiles para radicar». Preguntado con
precisión, la regla del área quedó así: los 22 días hábiles se cuentan **desde
la fecha de la factura** (la fecha de expedición que trae la fuente, CxC.Fecha).

Dos cuidados que no son adorno:

  · El conteo de días hábiles usa el calendario colombiano completo
    (`festivos_colombia`), el mismo del control de prescripción del ADRES: se
    cuenta desde el día siguiente a la factura y los festivos que caen en
    lunes por la Ley Emiliani están bien puestos.
  · La cifra «22 días hábiles» es una regla operativa fijada por el área de
    pre-auditoría, no una cita normativa: este repositorio ya tuvo el problema
    de una cita legal inventada con ese mismo número, y por eso acá queda
    escrito de dónde sale de verdad.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from app.services.festivos_colombia import dias_habiles_entre

# Regla del área (Yesid, 22-09-2026): días hábiles desde la fecha de la
# factura dentro de los cuales hay que radicarla.
PLAZO_DIAS_HABILES = 22


def _como_fecha(v) -> Optional[date]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def dias_habiles_desde(f_factura, hoy: Optional[date] = None) -> Optional[int]:
    """Días hábiles corridos desde la fecha de la factura hasta hoy.

    `None` cuando la factura no trae fecha: sin fecha no hay plazo que contar,
    y eso se dice en vez de poner un cero que parecería «recién expedida».
    """
    desde = _como_fecha(f_factura)
    if desde is None:
        return None
    hoy = hoy or date.today()
    return dias_habiles_entre(desde, hoy)


def dictamen_plazo(f_factura, hoy: Optional[date] = None, ya_radicada: bool = False) -> dict:
    """El plazo de una factura, listo para una celda del Excel o un aviso.

    Devuelve `dias_habiles` (int o None), `vencida` (True/False/None) y
    `texto`, que es lo que lee el auditor:

      · «VENCIDA»  — pasaron más de 22 días hábiles y sigue sin radicar;
      · «VIGENTE»  — todavía alcanza;
      · «ya radicada» — el plazo dejó de correr: la factura ya se radicó;
      · «sin fecha de factura» — la fuente no trajo la fecha.
    """
    dias = dias_habiles_desde(f_factura, hoy)
    if dias is None:
        return {"dias_habiles": None, "vencida": None, "texto": "sin fecha de factura"}
    if ya_radicada:
        return {"dias_habiles": dias, "vencida": None, "texto": "ya radicada"}
    if dias > PLAZO_DIAS_HABILES:
        return {"dias_habiles": dias, "vencida": True, "texto": "VENCIDA"}
    quedan = PLAZO_DIAS_HABILES - dias
    return {
        "dias_habiles": dias,
        "vencida": False,
        "texto": f"VIGENTE (quedan {quedan} háb.)",
    }
