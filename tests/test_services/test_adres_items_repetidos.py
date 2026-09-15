"""Avisar cuando el ADRES glosa dos veces un servicio facturado una sola vez.

15-09-2026, reportado por Yesid: «hay veces que el ADRES me lo glosa dos veces
un servicio que yo he facturado una sola vez y si aceptan este precio dos veces
me saldra este servicio duplicado y aceptado dos veces».

El caso que lo mostró es la factura **HUS405985** (paquete 31078): el CUPS
19399 —FACTOR RH ANTI D, $104.300— viene con la causal 4308 y otra vez con la
3209, separadas por cuatro filas. El gestor lo resolvió a mano, escribiendo en
la observación del 4308: «ITEM ACEPTADO POR PERTINENCIA CON CODIGO GLOSA 3209
ASI: ...». Este aviso es para que no le vuelva a tocar.
"""

from __future__ import annotations

from app.models.db import GlosaAdresRecord
from app.services.preauditoria_adres import items_repetidos


def _g(codigo, causal, glosado, *, id_=None, desc="", aceptado=0.0, total=False, consecutivo=""):
    return GlosaAdresRecord(
        id=id_,
        paquete_id=1,
        factura_clave="405985",
        factura="HUS405985",
        codigo=codigo,
        descripcion=desc or codigo,
        causal_codigo=causal,
        valor_glosado=glosado,
        valor_aceptado=aceptado,
        glosa_total=total,
        consecutivo=consecutivo,
    )


# Las filas del caso real, en el orden salteado en que llegan del ADRES.
def _hus405985(**cambios):
    aceptado = cambios.get("aceptado", {})
    return [
        _g("31121", "3209", 159400, id_=1, desc="Pericardio, pleura o tórax"),
        _g("", "2110", 2226300, id_=2, desc="CEMENTO PARA VERTEBROPLASTIA"),
        _g("19400", "3209", 38800, id_=3, desc="Factor Rh (C, c, E, e)"),
        _g("", "2110", 2990899, id_=4, desc="KIT DE BIOPSIA VERTEBRAL"),
        _g("19304", "3209", 36200, id_=5, desc="Cuadro hemático"),
        _g(
            "19399",
            "4308",
            104300,
            id_=6,
            desc="Factor Rh anti D o factor D",
            aceptado=aceptado.get("4308", 0),
        ),
        _g("31121", "3108", 159400, id_=7, desc="Pericardio, pleura o tórax"),
        _g("", "4406", 2990899, id_=8, desc="KIT DE BIOPSIA VERTEBRAL"),
        _g("31121", "3209", 159400, id_=9, desc="Pericardio, pleura o tórax"),
        _g(
            "19399",
            "3209",
            104300,
            id_=10,
            desc="Factor Rh anti D o factor D",
            aceptado=aceptado.get("3209", 0),
        ),
        _g("31121", "3108", 159400, id_=11, desc="Pericardio, pleura o tórax"),
        _g("19304", "3209", 36200, id_=12, desc="Cuadro hemático"),
        _g("31109", "3108", 338600, id_=13, desc="Abdomen total"),
    ]


def _por_codigo(avisos):
    return {a["codigo"]: a for a in avisos}


class TestElCasoReal:
    def test_encuentra_el_servicio_repetido_aunque_no_venga_pegado(self):
        """Es todo el asunto: los dos renglones del 19399 llegan salteados."""
        avisos = _por_codigo(items_repetidos(_hus405985()))
        assert "19399" in avisos
        rh = avisos["19399"]
        assert rh["veces"] == 2
        assert sorted(rh["causales"]) == ["3209", "4308"]
        assert rh["servicios"] == 1  # UN servicio, glosado por dos motivos
        assert rh["tope"] == 104300

    def test_el_aviso_dice_que_es_un_solo_servicio_y_cuanto_vale(self):
        texto = _por_codigo(items_repetidos(_hus405985()))["19399"]["texto"]
        assert "UN solo servicio" in texto
        assert "$104.300" in texto
        assert "4308" in texto and "3209" in texto
        # No se le promete lo que el papel no cumple: la carta responde causal
        # por causal y ahí el valor sí se ve repetido.
        assert "causal por causal" in texto

    def test_el_aviso_dice_cuanto_ya_se_acepto_en_la_otra_causal(self):
        """El dato que necesita el que llega segundo a la factura."""
        avisos = _por_codigo(items_repetidos(_hus405985(aceptado={"3209": 104300})))
        texto = avisos["19399"]["texto"]
        assert "Ya hay $104.300 en la causal 3209" in texto
        assert avisos["19399"]["aceptado_por_causal"] == {"3209": 104300}

    def test_aceptar_en_las_dos_no_declara_el_doble(self):
        avisos = _por_codigo(items_repetidos(_hus405985(aceptado={"3209": 104300, "4308": 104300})))
        rh = avisos["19399"]
        assert rh["aceptado_escrito"] == 208600  # lo que se escribió
        assert rh["aceptado_declarado"] == 104300  # lo que se le declara al ADRES

    def test_las_cuatro_ecografias_salen_como_dos_servicios(self):
        """El 31121 viene 4 veces con 2 causales: el sistema no afirma que sea una.

        La historia clínica de esa factura dice que se hicieron dos estudios.
        Decir «es uno solo» le quitaría al hospital plata que sí le corresponde.
        """
        eco = _por_codigo(items_repetidos(_hus405985()))["31121"]
        assert eco["veces"] == 4
        assert eco["servicios"] == 2
        assert eco["tope"] == 318800
        assert "no puede saber" in eco["texto"]
        assert "detallado" in eco["texto"]

    def test_el_hemograma_repetido_con_la_misma_causal_son_dos_servicios(self):
        hemo = _por_codigo(items_repetidos(_hus405985()))["19304"]
        assert hemo["veces"] == 2 and hemo["servicios"] == 2
        assert hemo["tope"] == 72400

    def test_lo_que_solo_viene_una_vez_no_se_avisa(self):
        avisos = _por_codigo(items_repetidos(_hus405985()))
        assert "19400" not in avisos and "31109" not in avisos


class TestLoQueNoSeAfirma:
    def test_los_materiales_sin_cups_si_se_avisan(self):
        """El KIT DE BIOPSIA VERTEBRAL viene dos veces por $2.990.899.

        No trae código, pero la clave del ítem incluye el nombre del servicio,
        así que no se confunde con los otros materiales. Y tiene que avisarse:
        son 28 veces más plata que el FACTOR RH. Si el motor le pone tope a esa
        plata, el gestor se tiene que enterar.
        """
        avisos = [a for a in items_repetidos(_hus405985()) if a["valor_glosado"] == 2990899]
        assert len(avisos) == 1
        kit = avisos[0]
        assert kit["veces"] == 2 and kit["servicios"] == 1
        assert sorted(kit["causales"]) == ["2110", "4406"]
        assert "KIT DE BIOPSIA" in kit["texto"]

    def test_los_materiales_distintos_del_mismo_precio_no_se_confunden(self):
        """CEMENTO y CÁNULA no son el mismo material aunque costaran igual."""
        filas = [
            _g("", "2110", 500000, id_=1, desc="CEMENTO PARA VERTEBROPLASTIA"),
            _g("", "4406", 500000, id_=2, desc="CANULA BIPSY INGRESO CEMENTO"),
        ]
        assert items_repetidos(filas) == []

    def test_dos_servicios_con_consecutivo_propio_no_se_juntan(self):
        """El ADRES numera cada ítem: consecutivos distintos son servicios distintos."""
        filas = [
            _g("19399", "4308", 104300, id_=1, desc="Factor Rh anti D", consecutivo="7"),
            _g("19399", "3209", 104300, id_=2, desc="Factor Rh anti D", consecutivo="12"),
        ]
        assert items_repetidos(filas) == []

    def test_las_glosas_totales_no_se_avisan(self):
        """La pantalla no las muestra: señalar una fila invisible confunde."""
        filas = [
            _g("TOT-1", "", 12000, id_=1, total=True),
            _g("TOT-1", "", 12000, id_=2, total=True),
        ]
        assert items_repetidos(filas) == []

    def test_sin_glosas_no_hay_avisos(self):
        assert items_repetidos([]) == []


class TestElOrden:
    def test_primero_lo_que_mas_se_repite(self):
        avisos = items_repetidos(_hus405985())
        assert [a["codigo"] for a in avisos][0] == "31121"  # viene 4 veces


class TestElAvisoDiceLaPlataCompleta:
    """El número con el que el gestor decide no puede salir corto."""

    def test_suma_lo_aceptado_cuando_la_causal_viene_en_dos_renglones(self):
        """31121 PERICARDIO: dos ecografías, las dos glosadas por la 3209.

        Con un diccionario por causal el segundo renglón pisaba al primero y el
        aviso decía $159.400 cuando ya había $318.800 escritos.
        """
        filas = [
            _g("31121", "3209", 159400, id_=1, desc="Pericardio", aceptado=159400),
            _g("31121", "3108", 159400, id_=2, desc="Pericardio"),
            _g("31121", "3209", 159400, id_=3, desc="Pericardio", aceptado=159400),
            _g("31121", "3108", 159400, id_=4, desc="Pericardio"),
        ]
        aviso = items_repetidos(filas)[0]
        assert aviso["aceptado_por_causal"] == {"3209": 318800.0}
        assert "$318.800" in aviso["texto"]


class TestCuantosServiciosSon:
    """La cuenta que decide el tope. Si sale corta, se recorta plata."""

    def test_una_causal_que_se_repite_tres_veces_son_tres_servicios(self):
        """El caso que casi cuesta la mitad de una factura.

        Cuatro renglones con causales 4302, 4302, 4302 y 4308: la división
        4 // 2 da 2, pero la causal 4302 sola ya aparece tres veces. Son por lo
        menos TRES servicios, y contar dos le recortaría al hospital la mitad
        de lo que tiene derecho a reconocer.
        """
        filas = [
            _g("19942122-09", "4302", 26075, id_=1, desc="OMEPRAZOL"),
            _g("19942122-09", "4302", 26075, id_=2, desc="OMEPRAZOL"),
            _g("19942122-09", "4302", 26075, id_=3, desc="OMEPRAZOL"),
            _g("19942122-09", "4308", 26075, id_=4, desc="OMEPRAZOL"),
        ]
        aviso = items_repetidos(filas)[0]
        assert aviso["servicios"] == 4
        assert aviso["tope"] == 104300

    def test_el_ciclo_completo_de_causales_si_se_junta(self):
        """3209, 3108, 3209, 3108: cada causal dos veces = dos servicios."""
        filas = [
            _g("31121", c, 159400, id_=i + 1, desc="Pericardio")
            for i, c in enumerate(["3209", "3108", "3209", "3108"])
        ]
        assert items_repetidos(filas)[0]["servicios"] == 2
