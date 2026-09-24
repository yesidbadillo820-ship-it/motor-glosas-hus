"""El plazo de 12 días hábiles de Facturación para entregar la factura.

23-09-2026, reunión con Facturación (relatada por Yesid): 12 días hábiles
desde que se genera la factura hasta que le llega a Pre-auditoría (el
oficio de recepción). Dos mediciones: si YA llegó, se cuenta hasta esa
llegada (congelado); si no, hasta hoy (sigue corriendo).
"""

from datetime import date, datetime

from app.services.plazo_envio_facturacion import (
    PLAZO_DIAS_HABILES_FACTURACION,
    dictamen_envio,
)

HOY = date(2026, 9, 23)


class TestSinFechaDeFactura:
    def test_no_inventa_un_cero(self):
        d = dictamen_envio(None, hoy=HOY)
        assert d == {"dias_habiles": None, "vencida": None, "texto": "sin fecha de factura"}


class TestTodaviaNoHaLlegado:
    """Sin f_recibido: el reloj sigue corriendo, se cuenta hasta HOY."""

    def test_pasados_12_habiles_esta_vencida(self):
        # Del 20-08-2026 al 23-09-2026 hay más de 12 días hábiles.
        d = dictamen_envio(date(2026, 8, 20), hoy=HOY)
        assert d["vencida"] is True
        assert d["texto"] == "VENCIDA"
        assert d["dias_habiles"] > PLAZO_DIAS_HABILES_FACTURACION

    def test_dentro_del_plazo_dice_cuanto_le_queda(self):
        d = dictamen_envio(date(2026, 9, 18), hoy=HOY)
        assert d["vencida"] is False
        assert "VIGENTE" in d["texto"]
        assert d["dias_habiles"] < PLAZO_DIAS_HABILES_FACTURACION

    def test_acepta_datetime_porque_asi_viene_de_la_base(self):
        d = dictamen_envio(datetime(2026, 8, 20, 9, 0), hoy=HOY)
        assert d["vencida"] is True

    def test_fecha_futura_no_revienta(self):
        d = dictamen_envio(date(2026, 10, 1), hoy=HOY)
        assert d["dias_habiles"] == 0
        assert d["vencida"] is False


class TestYaLlego:
    """Con f_recibido: el reloj YA PARÓ — se cuenta hasta esa llegada, no
    hasta hoy (si no, un oficio recibido hace meses seguiría 'empeorando')."""

    def test_llego_a_tiempo(self):
        d = dictamen_envio(date(2026, 9, 1), f_recibido=date(2026, 9, 10), hoy=HOY)
        assert d["vencida"] is False
        assert "A TIEMPO" in d["texto"]
        assert d["dias_habiles"] <= PLAZO_DIAS_HABILES_FACTURACION

    def test_llego_tarde_dice_cuantos_dias_de_mas(self):
        # Factura del 01-06-2026, llegó el 15-07-2026: muy tarde.
        d = dictamen_envio(date(2026, 6, 1), f_recibido=date(2026, 7, 15), hoy=HOY)
        assert d["vencida"] is True
        assert "TARDÍA" in d["texto"]
        assert "de más" in d["texto"]

    def test_el_conteo_no_sigue_creciendo_despues_de_llegar(self):
        """La medida queda congelada en la llegada, sin importar qué tan
        lejos esté HOY de esa fecha."""
        d_hoy_cerca = dictamen_envio(
            date(2026, 6, 1), f_recibido=date(2026, 6, 10), hoy=date(2026, 6, 15)
        )
        d_hoy_lejos = dictamen_envio(
            date(2026, 6, 1), f_recibido=date(2026, 6, 10), hoy=date(2027, 6, 15)
        )
        assert d_hoy_cerca["dias_habiles"] == d_hoy_lejos["dias_habiles"]
        assert d_hoy_cerca["texto"] == d_hoy_lejos["texto"]

    def test_acepta_datetime_en_los_dos_lados(self):
        d = dictamen_envio(
            datetime(2026, 9, 1, 8, 0), f_recibido=datetime(2026, 9, 10, 14, 0), hoy=HOY
        )
        assert d["vencida"] is False
