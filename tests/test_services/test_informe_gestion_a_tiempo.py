"""«A tiempo» del informe de gestión, con la misma cuenta de Vencimientos.

04-11-2026, arreglo de «Vencidas». El plazo para contestar se cuenta en días
hábiles desde la recepción de la glosa, y el último día todavía es a tiempo: es
la cuenta de Vencimientos, que solo marca VENCIDA por debajo de 0. El informe
pedía que sobrara al menos un día, así que una glosa contestada el último día
salía «fuera de tiempo».

El mismo día, PN-24: el plazo pasa de 20 a 15 días hábiles para todas las
entidades. Yesid: «15 días para todas, así estandarizamos y nos curamos en
salud».
"""

from __future__ import annotations

from datetime import date

from app.services.informe_gestion import _respuesta

BASE = date(2026, 9, 1)  # martes; septiembre de 2026 no tiene festivos


def test_contestada_el_dia_quince_es_a_tiempo():
    assert _respuesta(BASE, date(2026, 9, 22)) == (15, True)


def test_contestada_el_dia_dieciseis_ya_no():
    assert _respuesta(BASE, date(2026, 9, 23)) == (16, False)


def test_sin_las_dos_fechas_no_cuenta():
    assert _respuesta(None, date(2026, 9, 30)) == (None, False)
    assert _respuesta(BASE, None) == (None, False)
