"""«A tiempo» del informe de gestión, con la misma cuenta de Vencimientos.

04-11-2026, arreglo de «Vencidas». El plazo es de 20 días hábiles desde la
recepción de la glosa, y el día 20 todavía es a tiempo: es la cuenta de la
extemporaneidad del motor (`dias > 20`) y la de Vencimientos, que solo marca
VENCIDA por debajo de 0. El informe pedía que sobrara al menos un día, así que
una glosa contestada el último día salía «fuera de tiempo».
"""

from __future__ import annotations

from datetime import date

from app.services.informe_gestion import _respuesta

BASE = date(2026, 9, 1)  # martes; septiembre de 2026 no tiene festivos


def test_contestada_el_dia_veinte_es_a_tiempo():
    assert _respuesta(BASE, date(2026, 9, 29)) == (20, True)


def test_contestada_el_dia_veintiuno_ya_no():
    assert _respuesta(BASE, date(2026, 9, 30)) == (21, False)


def test_sin_las_dos_fechas_no_cuenta():
    assert _respuesta(None, date(2026, 9, 30)) == (None, False)
    assert _respuesta(BASE, None) == (None, False)
