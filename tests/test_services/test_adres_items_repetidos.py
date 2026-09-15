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


def _g(codigo, causal, glosado, *, id_=None, desc="", aceptado=0.0, total=False):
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
    def test_los_materiales_sin_cups_no_se_avisan(self):
        """Las dos filas de $2.990.899 del KIT DE BIOPSIA quedan por fuera.

        Sin código, la clave del ítem se reduce a (factura, valor) y dos
        materiales distintos del mismo precio saldrían como si fueran uno.
        Son $2,9 millones: donde no hay evidencia, no se afirma.
        """
        avisos = items_repetidos(_hus405985())
        assert all(a["codigo"] for a in avisos)
        assert not [a for a in avisos if a["valor_glosado"] == 2990899]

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
