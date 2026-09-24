"""Reglas del trámite de glosas aceptadas, con los casos que salieron de los datos.

Cada prueba nace de algo que pasó de verdad en los consolidados de junio,
julio y agosto de 2026, no de un caso inventado.
"""

from __future__ import annotations

from tools.completar_tramite_glosas_aceptadas import (
    a_numero,
    buscar_subconjunto,
    cifra_encabezado,
    numero_de_acta,
    parsear_obs,
)


class TestLectorDePesos:
    """El lector propio leía cero cuando el valor venía en formato colombiano."""

    def test_formato_colombiano_no_se_vuelve_cero(self):
        assert a_numero("1.234.567") == 1234567
        assert a_numero("$114.900") == 114900

    def test_miles_con_coma(self):
        # La circularización mezcla separadores: hay filas con $163,325.
        assert a_numero("163,325") == 163325

    def test_centavos_se_descartan(self):
        assert a_numero("1.365,50") == 1365

    def test_vacio_es_cero(self):
        assert a_numero(None) == 0


class TestCifraDentroDelTextoDelActa:
    """Sirve para cazar el texto que anuncia una cifra distinta a su valor."""

    def test_lee_la_primera_cifra(self):
        assert cifra_encabezado("ACEPTA LA GLOSA POR VALOR DE $198.100, CORRESP") == 198100

    def test_acepta_los_dos_separadores(self):
        assert cifra_encabezado("ACEPTA GLOSA PARCIAL POR $163,325 COD 039101") == 163325

    def test_tolera_espacio_tras_el_signo(self):
        assert cifra_encabezado("ACEPTA GLOSA POR $ 62.300 EN RESPUESTA") == 62300

    def test_sin_cifra_devuelve_nada(self):
        assert cifra_encabezado("CONTRATO N.º 068-5-200004-26 SIN CIFRA") is None


class TestNumeroDeActa:
    def test_celda_con_solo_el_numero(self):
        assert numero_de_acta(862) == 862

    def test_celda_con_texto(self):
        # Julio traía la columna escrita así.
        assert numero_de_acta("Acta No. 828") == 828
        assert numero_de_acta("ACTA No. 858") == 858

    def test_celda_vacia(self):
        assert numero_de_acta(None) is None


class TestSubconjuntoQueCuadra:
    def test_solo_entran_los_renglones_aceptados(self):
        """Los de valor 0 son los levantados: no pueden entrar en una nota crédito.

        Sumar cero no altera el total, así que si entraran la comprobación de
        'cuadra exacto' los dejaría pasar igual — este es el defecto que hacía
        que una nota crédito arrancara diciendo 'ESE HUS NO ACEPTA GLOSA'.
        """
        assert buscar_subconjunto([100, 0, 0, 50], 150) == [0, 3]

    def test_un_solo_renglon_que_da_el_valor(self):
        assert buscar_subconjunto([12000, 479700], 479700) == [1]

    def test_cuando_ninguna_combinacion_da_el_valor(self):
        # El caso real: el acta suma 4.557.800 y la nota acredita 4.557.805.
        assert buscar_subconjunto([1357400, 1057500, 998400], 4557805) is None


class TestObservacionDeLaNotaCredito:
    OBS = (
        "GLOSA VIG ACTUAL | Administrativo | SE REALIZA NC SEGUN ACTA DE "
        "CONCILIACION N° 599 DE 14/11/2025, FIRMADA POR EL AREA DE GLOSAS, "
        "DONDE: EN CONCILIACION LA ESE HUS ACEPTA GLOSA TOTAL DE $10.218"
    )

    def test_saca_acta_fecha_y_respuesta(self):
        acta, fecha, respuesta = parsear_obs(self.OBS)
        assert acta == 599
        assert (fecha.year, fecha.month, fecha.day) == (2025, 11, 14)
        assert respuesta.startswith("EN CONCILIACION LA ESE HUS ACEPTA")

    def test_fecha_escrita_con_letras(self):
        acta, fecha, _ = parsear_obs(
            "SE REALIZA NC SEGUN ACTA DE CONCILIACION N. 825 DEL 07 DE JULIO DE 2026, DONDE: "
            "EN CONCILIACION ESE HUS ACEPTA GLOSA POR $1.357.400"
        )
        assert acta == 825
        assert (fecha.year, fecha.month, fecha.day) == (2026, 7, 7)

    def test_no_toma_una_fecha_del_cuerpo_del_argumento(self):
        """La fecha solo vale si acompaña al número de acta, no si está en el texto."""
        _, fecha, _ = parsear_obs(
            "SE REALIZA NC SEGUN ACTA DE CONCILIACION N° 862, DONDE: EN CONCILIACION "
            "ESE HUS ACEPTA LA ESTANCIA DEL DIA 29/01/2026 POR MAYOR VALOR COBRADO"
        )
        assert fecha is None

    def test_observacion_con_el_texto_repetido(self):
        """Hubo notas con la misma frase escrita dos veces seguidas."""
        frase = "EN CONCILIACION ESE HUS ACEPTA GLOSA TOTAL POR MAYOR VALOR COBRADO EN LABORATORIO"
        _, _, respuesta = parsear_obs(f"ACTA N° 599 DE 14/11/2025, DONDE: {frase} {frase}")
        assert respuesta.count("EN CONCILIACION") == 1

    def test_sin_acta_no_revienta(self):
        acta, fecha, _ = parsear_obs("NOTA CREDITO SIN REFERENCIA DE ACTA")
        assert acta is None and fecha is None

    def test_observacion_vacia(self):
        assert parsear_obs(None) == (None, None, "")


class TestTipoDeTramite:
    """La celda del tipo decide si la fila se rehace; TRAMITE nunca se toca."""

    @staticmethod
    def _es_acta(valor):
        from tools.completar_tramite_glosas_aceptadas import normalizar

        return normalizar(valor).startswith("ACTA")

    def test_acta_simple(self):
        assert self._es_acta("ACTA")
        assert self._es_acta("Acta")

    def test_acta_con_el_nombre_del_gestor_pegado(self):
        # Agosto trajo una fila escrita así.
        assert self._es_acta("ACTA- ALBA")

    def test_tramite_nunca_entra(self):
        assert not self._es_acta("TRAMITE")
        assert not self._es_acta("Tramite")
