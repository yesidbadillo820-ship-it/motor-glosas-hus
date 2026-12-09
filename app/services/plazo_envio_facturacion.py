"""El plazo de Facturación para entregar la factura a Pre-auditoría: 12 días hábiles.

23-09-2026, reunión con Facturación (relatada por Yesid): ellos tienen **12
días hábiles, contados desde que se genera la factura**, para entregarla a
Cartera/Pre-auditoría y que se audite. El reloj se detiene cuando la
factura entra por un oficio de recepción — la misma fecha que el sistema
ya guarda como `f_recibido` de cada factura (respuesta de Yesid, 23-09-2026:
«cuando llega el oficio que la trae a Pre-auditoría»).

Dos situaciones, dos mediciones distintas:

  · **Ya llegó** (`f_recibido` conocido): el reloj YA PARÓ. Se cuentan los
    días hábiles entre la factura y esa llegada — una medida congelada, no
    «desde la factura hasta hoy» (eso seguiría creciendo para siempre y no
    diría nada de qué tan rápido llegó).
  · **Todavía no ha llegado** (no hay oficio que la traiga): el reloj SIGUE
    CORRIENDO. Se cuenta desde la factura hasta HOY, igual que el plazo de
    radicar (`plazo_radicacion.py`).

Es un acuerdo operativo entre las dos áreas, no una norma legal: se deja
constancia acá por la misma razón que el otro plazo — este repositorio ya
tuvo el problema de una cita legal inventada con un número de días parecido.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from app.services.festivos_colombia import dias_habiles_entre

# Regla del área (Yesid, 23-09-2026, acuerdo con Facturación): días hábiles
# desde que se genera la factura hasta que le llega a Pre-auditoría.
PLAZO_DIAS_HABILES_FACTURACION = 12
# El día de ese acuerdo. Lo que llegó antes no tenía este plazo: el RESUMEN del
# consolidado cuenta las tardías también solo desde ese día (P-270).
ACUERDO_CON_FACTURACION = date(2026, 9, 23)


def _como_fecha(v) -> Optional[date]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


def dictamen_envio(f_factura, f_recibido=None, hoy: Optional[date] = None) -> dict:
    """El plazo de envío de UNA factura, listo para una celda o un listado.

    Devuelve `dias_habiles` (int o None), `vencida` (True/False/None) y
    `texto`:

      · sin `f_factura` → «sin fecha de factura» (no hay desde cuándo contar);
      · sin `f_recibido` (aún no llega) → «VENCIDA» o «VIGENTE (quedan N háb.)»,
        contado hasta HOY;
      · con `f_recibido` (ya llegó) → «A TIEMPO (tardó N háb.)» o
        «TARDÍA (tardó N háb., M de más)», contado hasta esa llegada — el
        número queda fijo para siempre, no sigue creciendo.
    """
    desde = _como_fecha(f_factura)
    if desde is None:
        return {"dias_habiles": None, "vencida": None, "texto": "sin fecha de factura"}

    llego = _como_fecha(f_recibido)
    if llego is not None:
        dias = dias_habiles_entre(desde, llego)
        if dias > PLAZO_DIAS_HABILES_FACTURACION:
            de_mas = dias - PLAZO_DIAS_HABILES_FACTURACION
            return {
                "dias_habiles": dias,
                "vencida": True,
                "texto": f"TARDÍA (tardó {dias} háb., {de_mas} de más)",
            }
        return {
            "dias_habiles": dias,
            "vencida": False,
            "texto": f"A TIEMPO (tardó {dias} háb.)",
        }

    hoy = hoy or date.today()
    dias = dias_habiles_entre(desde, hoy)
    if dias > PLAZO_DIAS_HABILES_FACTURACION:
        return {"dias_habiles": dias, "vencida": True, "texto": "VENCIDA"}
    quedan = PLAZO_DIAS_HABILES_FACTURACION - dias
    return {
        "dias_habiles": dias,
        "vencida": False,
        "texto": f"VIGENTE (quedan {quedan} háb.)",
    }
