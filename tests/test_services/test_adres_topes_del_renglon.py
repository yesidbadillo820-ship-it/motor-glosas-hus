"""No se puede aceptar más plata ni más ítems de los que el ADRES glosó.

15-09-2026, reportado por Yesid con la factura **HUS405942**: el ADRES glosó
$100 en la causal 4302 (reclamó $85.900, aprobó $85.800) y el gestor escribió
500 en la casilla de aceptado. El sistema lo guardó sin decir nada.

Aceptar es reconocer plata. Reconocer más de la que le glosaron descuadra la
factura, y el descuadre aparece mucho después — cuando ya nadie se acuerda de
dónde salió. Estas pruebas son el candado.
"""

from __future__ import annotations

import pytest

from app.services.preauditoria_adres import (
    cantidad_en_discusion,
    revisar_topes_del_renglon,
)


class TestLaPlata:
    def test_aceptar_exactamente_lo_glosado_es_lo_normal(self):
        revisar_topes_del_renglon(valor_glosado=37600, valor_aceptado=37600)

    def test_aceptar_menos_tambien(self):
        revisar_topes_del_renglon(valor_glosado=37600, valor_aceptado=20000)

    def test_el_caso_de_yesid_500_sobre_100_se_rechaza(self):
        """HUS405942, causal 4302: glosaron $100 y se escribieron $500."""
        with pytest.raises(ValueError) as e:
            revisar_topes_del_renglon(
                valor_glosado=100,
                cant_reclamada=1,
                cant_aprobada=1,
                valor_aceptado=500,
                causal="4302",
            )
        # El gestor tiene que poder leer CUÁNTO era el tope, no un «error 400».
        assert "$100" in str(e.value)
        assert "4302" in str(e.value)

    def test_el_mensaje_no_es_para_programadores(self):
        with pytest.raises(ValueError) as e:
            revisar_topes_del_renglon(valor_glosado=100, valor_aceptado=500)
        texto = str(e.value)
        assert "No se puede aceptar" in texto
        assert "Escriba" in texto
        assert "None" not in texto and "valor_aceptado" not in texto

    def test_un_valor_negativo_se_rechaza(self):
        with pytest.raises(ValueError):
            revisar_topes_del_renglon(valor_glosado=37600, valor_aceptado=-500)

    def test_un_renglon_sin_plata_glosada_se_deja_como_estaba(self):
        """Topar en cero cambiaría lo que sale impreso; eso no se decide acá."""
        revisar_topes_del_renglon(valor_glosado=0, valor_aceptado=5000)
        revisar_topes_del_renglon(valor_glosado=None, valor_aceptado=5000)

    def test_los_centavos_de_excel_no_tumban_un_guardado_bueno(self):
        """El reporte llega de Excel: 104300.0 y 104300 son lo mismo."""
        revisar_topes_del_renglon(valor_glosado=104300, valor_aceptado=104300.004)

    def test_sin_valor_no_se_mira_la_plata(self):
        """Guardar solo la observación o el centro de costos no toca el tope."""
        revisar_topes_del_renglon(valor_glosado=100, valor_aceptado=None)

    def test_el_mensaje_no_pide_escribir_una_cifra_que_tambien_se_rechaza(self):
        """Con centavos, el techo se escribe redondeado HACIA ABAJO.

        Con $100,60 glosados, redondear a «$101» dejaba al gestor dando
        vueltas: el mensaje le pedía escribir $101 y $101 también se rechazaba.
        """
        with pytest.raises(ValueError) as e:
            revisar_topes_del_renglon(valor_glosado=100.60, valor_aceptado=200)
        assert "$100" in str(e.value)
        assert "$101" not in str(e.value)
        # Y lo que el mensaje dice que se puede escribir, se puede escribir.
        revisar_topes_del_renglon(valor_glosado=100.60, valor_aceptado=100)


class TestLaCantidad:
    def test_aceptar_los_items_glosados_es_lo_normal(self):
        revisar_topes_del_renglon(
            valor_glosado=9200, cant_reclamada=3, cant_aprobada=1, cantidad_aceptada="2"
        )

    def test_declarar_mas_items_de_los_glosados_se_rechaza(self):
        with pytest.raises(ValueError) as e:
            revisar_topes_del_renglon(
                valor_glosado=9200, cant_reclamada=3, cant_aprobada=1, cantidad_aceptada="3"
            )
        assert "2" in str(e.value)

    def test_una_glosa_de_tarifa_deja_declarar_el_item_reclamado(self):
        """HUS405942: 1 reclamado, 1 aprobado, $100 glosados.

        La cantidad glosada da 0 porque no le glosaron cantidad sino tarifa.
        Si el tope fuera la glosada a secas, esta factura quedaría trancada.
        """
        revisar_topes_del_renglon(
            valor_glosado=100, cant_reclamada=1, cant_aprobada=1, cantidad_aceptada="1"
        )

    def test_una_cantidad_vacia_pasa_siempre(self):
        """Es lo que manda la pantalla cuando el gestor deja de aceptar."""
        revisar_topes_del_renglon(valor_glosado=100, cant_reclamada=1, cantidad_aceptada="")

    def test_el_texto_libre_de_la_macro_se_respeta(self):
        """La casilla es de texto: la macro escribía «2 UND» o «SEGÚN ANEXO»."""
        for escrito in ("2 UND", "SEGÚN ANEXO", "N/A"):
            revisar_topes_del_renglon(
                valor_glosado=9200, cant_reclamada=3, cant_aprobada=1, cantidad_aceptada=escrito
            )

    def test_la_coma_decimal_se_entiende(self):
        with pytest.raises(ValueError):
            revisar_topes_del_renglon(
                valor_glosado=9200, cant_reclamada=1, cant_aprobada=0, cantidad_aceptada="2,5"
            )

    def test_una_cantidad_negativa_se_rechaza(self):
        with pytest.raises(ValueError):
            revisar_topes_del_renglon(
                valor_glosado=9200, cant_reclamada=3, cant_aprobada=1, cantidad_aceptada="-1"
            )

    def test_un_numero_imposible_no_tumba_el_guardado(self):
        """«inf» y «nan» son números para Python pero no son cantidades.

        Sin atajarlos, escribirlos reventaba con un error de programador en la
        pantalla del auditor, y eso el repo no lo permite.
        """
        for escrito in ("inf", "-inf", "nan", "Infinity"):
            revisar_topes_del_renglon(
                valor_glosado=9200, cant_reclamada=3, cant_aprobada=1, cantidad_aceptada=escrito
            )

    def test_sin_cantidades_cargadas_no_se_valida(self):
        revisar_topes_del_renglon(
            valor_glosado=9200, cant_reclamada=None, cant_aprobada=None, cantidad_aceptada="4"
        )


class TestCuantosItemsHayEnDiscusion:
    def test_los_glosados_cuando_los_hay(self):
        assert cantidad_en_discusion(3, 1) == 2

    def test_los_reclamados_cuando_la_glosa_es_de_tarifa(self):
        assert cantidad_en_discusion(1, 1) == 1

    def test_cero_cuando_no_hay_nada_cargado(self):
        assert cantidad_en_discusion(None, None) == 0
        assert cantidad_en_discusion(0, 0) == 0


class TestLaPlataNoTieneMilesimas:
    """13-11-2026, paquete ADRES 31112, HUS466438.

    El gestor escribió «138.829» en el valor aceptado —el punto de miles de
    Colombia— y se guardaron $138,83: la carta salió «POR VALOR $139».
    """

    def test_el_punto_de_miles_se_rechaza_y_dice_que_escribir(self):
        with pytest.raises(ValueError) as e:
            revisar_topes_del_renglon(valor_glosado=768300, valor_aceptado=138.829)
        texto = str(e.value)
        assert "milésimas" in texto
        assert "escriba 138829" in texto

    def test_los_centavos_si_se_pueden(self):
        revisar_topes_del_renglon(valor_glosado=768300, valor_aceptado=512.4)
        revisar_topes_del_renglon(valor_glosado=768300, valor_aceptado=1698.83)

    def test_aceptar_todo_lo_glosado_pasa_aunque_traiga_milesimas(self):
        """Es lo que manda la página al marcar SE ACEPTA: el glosado tal cual."""
        revisar_topes_del_renglon(valor_glosado=100.605, valor_aceptado=100.605)

    def test_con_cuatro_decimales_no_se_inventa_la_cifra(self):
        with pytest.raises(ValueError) as e:
            revisar_topes_del_renglon(valor_glosado=768300, valor_aceptado=12.3456)
        assert "milésimas" in str(e.value)
        assert "escriba" not in str(e.value)
