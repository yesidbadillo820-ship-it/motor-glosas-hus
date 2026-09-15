"""Al ADRES no se le declara dos veces la misma plata — 19-08-2026.

El reporte del ADRES abre **un renglón por cada causal** del mismo ítem, y la
pantalla pide una decisión por renglón (así trabaja el gestor). El GLOSADO ya
sabía no contar dos veces —usa la marca `cuenta_valor`—; el ACEPTADO no.

Reproducido con el caso real: factura HUS311371, TAC DE CRÁNEO SIMPLE glosado
$700.000 con dos causales (3209 y 3106). Aceptando en las dos:

    KPI Valor glosado : $700.000
    KPI Aceptado      : $1.400.000   ← el doble
    Carta al ADRES    : «...ACEPTADA PARCIAL POR VALOR DE $1.400.000»

El arreglo **no** es copiar el filtro `cuenta_valor` al aceptado: si el gestor
objeta el renglón que cuenta y acepta el que no cuenta, el aceptado saldría
cero — otro dictamen falso, al revés. Se consolida por ítem con tope en lo
que ese servicio vale.

En el paquete 31078 el reporte repite renglones en 27 de 81 facturas, y son
las de más plata.

**15-09-2026.** El tope dejó de salir de la marca `cuenta_valor` y ahora sale
de las causales del propio grupo. La marca se calcula en el cargue mirando
renglones **seguidos**, y en la factura HUS405985 los renglones repetidos
llegan salteados: ahí la marca quedaba en «sí» en las 18 filas, el tope salía
al doble y el servicio 19399 —facturado una sola vez— se le podía declarar al
ADRES dos veces. Las causales no dependen del orden del archivo.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from glosas_adres_por_factura import (  # noqa: E402
    aceptado_sin_duplicar,
    aceptado_topado_por_servicio,
)

# El TAC del caso real: un ítem, glosado $700.000, dos causales.
TAC = ("HUS311371", "879101", 700000.0)


class TestLaReglaDeConsolidacion:
    """La regla VIEJA, la del tope por la marca `cuenta_valor`.

    Se conserva tal cual porque es con la que se respondieron y radicaron los
    paquetes que ya están cerrados. Renglones: `(clave, glosado, aceptado,
    cuenta_valor)`.
    """

    def test_aceptar_en_las_dos_causales_declara_el_item_una_vez(self):
        assert (
            aceptado_sin_duplicar([(TAC, 700000, 700000, True), (TAC, 700000, 700000, False)])
            == 700000
        )

    def test_repartir_la_aceptacion_entre_causales_suma(self):
        """300 en una causal y 400 en la otra son 700, no 400."""
        assert (
            aceptado_sin_duplicar([(TAC, 700000, 300000, True), (TAC, 700000, 400000, False)])
            == 700000
        )

    def test_aceptar_solo_en_el_renglon_que_no_cuenta_no_da_cero(self):
        """La trampa del arreglo fácil: filtrar por `cuenta_valor` daría $0."""
        assert (
            aceptado_sin_duplicar([(TAC, 700000, 0, True), (TAC, 700000, 700000, False)]) == 700000
        )

    def test_aceptacion_parcial_se_respeta(self):
        assert (
            aceptado_sin_duplicar([(TAC, 700000, 200000, True), (TAC, 700000, 0, False)]) == 200000
        )

    def test_dos_items_iguales_de_verdad_cuentan_los_dos(self):
        """Una factura puede traer el mismo medicamento cargado dos veces."""
        assert (
            aceptado_sin_duplicar([(TAC, 700000, 700000, True), (TAC, 700000, 700000, True)])
            == 1400000
        )

    def test_sin_aceptar_nada_da_cero(self):
        assert aceptado_sin_duplicar([(TAC, 700000, 0, True), (TAC, 700000, 0, False)]) == 0

    def test_items_distintos_no_se_mezclan(self):
        otro = ("HUS311371", "993101", 50000.0)
        assert (
            aceptado_sin_duplicar([(TAC, 700000, 700000, True), (otro, 50000, 50000, True)])
            == 750000
        )

    def test_sin_renglones_da_cero(self):
        assert aceptado_sin_duplicar([]) == 0


class TestLaReglaNuevaPorCausales:
    """La regla NUEVA, para las facturas que siguen abiertas.

    El tope sale de las causales del grupo, que no dependen del orden en que el
    ADRES imprimió el archivo. Renglones: `(clave, causal, glosado, aceptado)`.
    Los cuatro desenlaces de la regla vieja se conservan.
    """

    def test_aceptar_en_las_dos_causales_declara_el_item_una_vez(self):
        assert (
            aceptado_topado_por_servicio(
                [(TAC, "3209", 700000, 700000), (TAC, "3106", 700000, 700000)]
            )
            == 700000
        )

    def test_repartir_la_aceptacion_entre_causales_suma(self):
        assert (
            aceptado_topado_por_servicio(
                [(TAC, "3209", 700000, 300000), (TAC, "3106", 700000, 400000)]
            )
            == 700000
        )

    def test_aceptar_en_una_sola_de_las_dos_causales_no_da_cero(self):
        assert (
            aceptado_topado_por_servicio([(TAC, "3209", 700000, 0), (TAC, "3106", 700000, 700000)])
            == 700000
        )

    def test_aceptacion_parcial_se_respeta(self):
        assert (
            aceptado_topado_por_servicio([(TAC, "3209", 700000, 200000), (TAC, "3106", 700000, 0)])
            == 200000
        )

    def test_dos_items_iguales_de_verdad_cuentan_los_dos(self):
        """Se reconocen porque la causal se REPITE: mismo motivo, dos veces."""
        assert (
            aceptado_topado_por_servicio(
                [(TAC, "3209", 700000, 700000), (TAC, "3209", 700000, 700000)]
            )
            == 1400000
        )

    def test_un_ciclo_incompleto_de_causales_no_se_junta(self):
        """4302 tres veces y 4308 una: son al menos TRES servicios, no dos.

        Juntarlos le recortaría al hospital la mitad de la plata que tiene
        derecho a reconocer, y sin decírselo a nadie.
        """
        ome = ("HUS400002", "19942122-09", 26075.0)
        renglones = [
            (ome, "4302", 26075, 26075),
            (ome, "4302", 26075, 26075),
            (ome, "4302", 26075, 26075),
            (ome, "4308", 26075, 26075),
        ]
        assert aceptado_topado_por_servicio(renglones) == 104300

    def test_sin_renglones_da_cero(self):
        assert aceptado_topado_por_servicio([]) == 0


class TestElCasoDeLaHUS405985:
    """15-09-2026. El reporte trae el mismo servicio en renglones salteados.

    Factura HUS405985, paquete 31078. El CUPS **19399 FACTOR RH ANTI D** se
    facturó UNA sola vez y el reporte del ADRES lo trae DOS veces: una por la
    causal 4308 (tarifas) y otra por la 3209 (pertinencia), separadas por
    cuatro filas. La médica aceptó en una y el gestor podía aceptar en la otra.

    El gestor lo tuvo que resolver a mano, escribiendo en la observación del
    4308: «ITEM ACEPTADO POR PERTINENCIA CON CODIGO GLOSA 3209 ASI: ...».
    Eso es lo que este caso le quita de encima.
    """

    RH = ("HUS405985", "19399", 104300.0)
    ECO = ("HUS405985", "31121", 159400.0)

    def test_el_servicio_facturado_una_vez_se_declara_una_vez(self):
        assert (
            aceptado_topado_por_servicio(
                [(self.RH, "4308", 104300, 104300), (self.RH, "3209", 104300, 104300)]
            )
            == 104300
        )

    def test_la_regla_vieja_no_lo_veia(self):
        """La prueba del defecto: con la marca en «sí» el tope salía al doble.

        Y así llegan las 18 filas de esa factura, porque la marca se calcula
        mirando renglones seguidos y ahí vienen salteados.
        """
        assert (
            aceptado_sin_duplicar(
                [(self.RH, 104300, 104300, True), (self.RH, 104300, 104300, True)]
            )
            == 208600
        )

    def test_las_dos_ecografias_si_se_pueden_aceptar_las_dos(self):
        """El 31121 viene 4 veces con 2 causales: son DOS estudios, no uno.

        La historia clínica lo confirma —se hicieron dos ecografías— y por eso
        el tope no puede ser $159.400: dejaría al hospital sin reconocer una.
        """
        renglones = [
            (self.ECO, "3209", 159400, 159400),
            (self.ECO, "3108", 159400, 0),
            (self.ECO, "3209", 159400, 159400),
            (self.ECO, "3108", 159400, 0),
        ]
        assert aceptado_topado_por_servicio(renglones) == 318800

    def test_el_orden_en_que_llegan_los_renglones_no_cambia_nada(self):
        """Era todo el defecto: antes el tope dependía de que vinieran pegados."""
        pegados = [(self.RH, "4308", 104300, 104300), (self.RH, "3209", 104300, 104300)]
        salteados = [
            (self.RH, "4308", 104300, 104300),
            (self.ECO, "3108", 159400, 0),
            (self.RH, "3209", 104300, 104300),
        ]
        assert (
            aceptado_topado_por_servicio(pegados)
            == aceptado_topado_por_servicio(salteados)
            == 104300
        )


class TestLaCartaQueSeRadica:
    def _carta(self, aceptado_a: float, aceptado_b: float) -> str:
        from preauditar_glosas_adres import FilaMacro, armar_texto_respuesta

        def fila(causal: str, texto: str, aceptado: float) -> FilaMacro:
            return FilaMacro(
                factura="HUS311371",
                codigo="879101",
                descripcion="TAC DE CRANEO SIMPLE",
                valor_glosado=700000.0,
                codigo_numerico=causal,
                descripcion_glosa=texto,
                observacion="SE ACEPTA",
                cantidad_aceptada="1",
                valor_aceptado=aceptado,
                observacion_tecnico="",
            )

        return armar_texto_respuesta(
            [
                fila("3209", "Servicio no pertinente", aceptado_a),
                fila("3106", "Falta soporte de historia clinica", aceptado_b),
            ]
        )

    def test_el_encabezado_no_declara_el_doble(self):
        encabezado = self._carta(700000.0, 700000.0).split("\n")[0]
        assert "$700.000" in encabezado, encabezado
        assert "$1.400.000" not in encabezado

    def test_el_encabezado_respeta_la_aceptacion_parcial(self):
        encabezado = self._carta(200000.0, 0.0).split("\n")[0]
        assert "$200.000" in encabezado, encabezado

    def test_el_encabezado_no_declara_el_doble_ni_con_renglones_salteados(self):
        """HUS405985: los dos renglones del 19399 llegan separados.

        Es la prueba que faltaba. Antes del 15-09-2026 la carta declaraba
        $208.600 de un servicio de $104.300, porque el tope se sacaba de una
        marca que solo ve renglones pegados.
        """
        from preauditar_glosas_adres import FilaMacro, armar_texto_respuesta

        def fila(cups, desc, causal, glosado, aceptado):
            return FilaMacro(
                factura="HUS405985",
                codigo=cups,
                descripcion=desc,
                valor_glosado=glosado,
                codigo_numerico=causal,
                descripcion_glosa=f"{causal}- motivo",
                observacion="SE ACEPTA" if aceptado else "SE OBJETA",
                cantidad_aceptada="1" if aceptado else "",
                valor_aceptado=aceptado,
                observacion_tecnico="",
            )

        filas = [
            fila("19399", "Factor Rh anti D o factor D", "4308", 104300, 104300),
            fila("31121", "Pericardio, pleura o tórax", "3108", 159400, 0),
            fila("19304", "Cuadro hemático o hemograma", "3209", 36200, 0),
            fila("19399", "Factor Rh anti D o factor D", "3209", 104300, 104300),
        ]
        # Sin el arreglo —que es como se siguen armando las facturas ya
        # cerradas— la carta declara el doble. Es la prueba del defecto.
        assert "$208.600" in armar_texto_respuesta(filas).split("\n")[0]
        encabezado = armar_texto_respuesta(filas, topar_por_servicio=True).split("\n")[0]
        assert "$104.300" in encabezado, encabezado
        assert "$208.600" not in encabezado

    def test_dos_servicios_distintos_del_mismo_valor_no_se_confunden(self):
        """Sin el CUPS, la carta los agrupaba por (factura, "", valor glosado).

        Dos servicios distintos que por casualidad valen lo mismo y que el
        ADRES glosó por causales distintas caían en el mismo grupo, y la carta
        declaraba UNO cuando el hospital aceptó los DOS: le declaraba de MENOS.
        """
        from preauditar_glosas_adres import FilaMacro, armar_texto_respuesta

        def fila(cups, desc, causal):
            return FilaMacro(
                factura="HUS405985",
                codigo=cups,
                descripcion=desc,
                valor_glosado=159400.0,
                codigo_numerico=causal,
                descripcion_glosa=f"{causal}- motivo",
                observacion="SE ACEPTA",
                cantidad_aceptada="1",
                valor_aceptado=159400.0,
                observacion_tecnico="",
            )

        encabezado = armar_texto_respuesta(
            [
                fila("31121", "Pericardio, pleura o tórax", "3209"),
                fila("31109", "Abdomen total", "3108"),
            ],
            topar_por_servicio=True,
        ).split("\n")[0]
        assert "$318.800" in encabezado, encabezado
        assert "$159.400" not in encabezado
