"""El plazo de 22 días hábiles para radicar, contado desde la fecha de la factura.

22-09-2026, pedido de Yesid para el Excel del consolidado: «que salga si ya a
estas facturas se les venció los 22 días hábiles para radicar». La regla, ya
preguntada con precisión, cuenta desde la FECHA DE LA FACTURA (CxC.Fecha).

Fechas de referencia usadas acá (calendario colombiano real):
  · del 20-08-2026 al 22-09-2026 hay 23 días hábiles (VENCIDA);
  · del 21-08-2026 al 22-09-2026 hay 22 (VIGENTE, quedan 0: el día 22 aún
    alcanza — vencida es PASARSE del plazo, no llegar a él).
"""

from datetime import date, datetime

from app.services.plazo_radicacion import (
    PLAZO_DIAS_HABILES,
    dias_habiles_desde,
    dictamen_plazo,
)

HOY = date(2026, 9, 22)


class TestElConteoDeDiasHabiles:
    def test_del_20_de_agosto_al_22_de_septiembre_hay_23_habiles(self):
        assert dias_habiles_desde(date(2026, 8, 20), hoy=HOY) == 23

    def test_acepta_datetime_porque_asi_viene_de_la_base(self):
        assert dias_habiles_desde(datetime(2026, 8, 20, 10, 0), hoy=HOY) == 23

    def test_sin_fecha_no_hay_conteo(self):
        assert dias_habiles_desde(None, hoy=HOY) is None

    def test_un_texto_no_es_una_fecha(self):
        # La fuente siempre trae datetime; si algún día llega un texto, mejor
        # decir «sin fecha» que contar desde una fecha mal adivinada.
        assert dias_habiles_desde("2026-08-20", hoy=HOY) is None


class TestElDictamen:
    def test_pasadas_23_habiles_esta_vencida(self):
        d = dictamen_plazo(date(2026, 8, 20), hoy=HOY)
        assert d["vencida"] is True
        assert d["texto"] == "VENCIDA"
        assert d["dias_habiles"] == 23

    def test_en_el_dia_22_todavia_alcanza(self):
        d = dictamen_plazo(date(2026, 8, 21), hoy=HOY)
        assert d["dias_habiles"] == PLAZO_DIAS_HABILES
        assert d["vencida"] is False
        assert d["texto"] == "VIGENTE (quedan 0 háb.)"

    def test_una_factura_fresca_dice_cuanto_le_queda(self):
        d = dictamen_plazo(date(2026, 9, 10), hoy=HOY)
        assert d["vencida"] is False
        assert d["dias_habiles"] == 8
        assert d["texto"] == "VIGENTE (quedan 14 háb.)"

    def test_la_ya_radicada_no_se_marca_vencida(self):
        # El plazo dejó de correr: marcarla VENCIDA en rojo sería un susto falso.
        d = dictamen_plazo(date(2026, 1, 2), hoy=HOY, ya_radicada=True)
        assert d["vencida"] is None
        assert d["texto"] == "ya radicada"
        # …pero los días sí se informan, por si sirven de contexto.
        assert isinstance(d["dias_habiles"], int)

    def test_sin_fecha_lo_dice_en_vez_de_inventar_cero(self):
        d = dictamen_plazo(None, hoy=HOY)
        assert d == {"dias_habiles": None, "vencida": None, "texto": "sin fecha de factura"}

    def test_fecha_futura_no_revienta_ni_cuenta_negativo(self):
        d = dictamen_plazo(date(2026, 10, 15), hoy=HOY)
        assert d["dias_habiles"] == 0
        assert d["vencida"] is False
