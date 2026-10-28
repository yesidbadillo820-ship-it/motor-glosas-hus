"""«Lo que el motor leyó en la glosa» pinta el aviso del valor objetado bajo.

Prueba a mano de Yesid del 28-10-2026, caso 2: «$ 640.00» para una resonancia
magnética. El servidor manda `aviso_valor_objetado` (`/analizar/preview`); la
pantalla lo pinta debajo de lo leído, en ámbar y con la palabra «Revise», y la
cifra leída se queda como está. Corre la función de la página con Node.
"""

from __future__ import annotations

from test_panel_lo_que_el_motor_leyo import BASE, _pintar

AVISO = (
    "Revise el valor objetado: $ 640 parece bajo para RESONANCIA MAGNETICA DE CEREBRO "
    "(CUPS 883101), cuya tarifa SOAT plena 2026 es $ 3.924.200. ¿Quiso decir $ 640.000? "
    "El motor no lo cambió."
)


def test_pinta_el_aviso_y_deja_la_cifra():
    r = _pintar({**BASE, "valor_objetado": 640, "aviso_valor_objetado": AVISO})
    d = r["detec"]
    assert 'class="pa-aviso pa-aviso-revisar pa-prev-aviso" role="status"' in d
    assert "¿Quiso decir $ 640.000?" in d
    assert "$640" in d  # la cifra leída, sin cambiar


def test_sin_aviso_no_pinta_nada():
    r = _pintar({**BASE, "aviso_valor_objetado": ""})
    assert "pa-aviso" not in r["detec"]
    r = _pintar(dict(BASE))  # un servidor viejo, sin el dato
    assert "pa-aviso" not in r["detec"]


def test_el_aviso_se_escapa():
    r = _pintar({**BASE, "aviso_valor_objetado": "Revise <b>x</b>"})
    assert "<b>x</b>" not in r["detec"] and "&lt;b&gt;" in r["detec"]
