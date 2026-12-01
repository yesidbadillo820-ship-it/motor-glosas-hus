"""El servicio de la glosa sale del mismo renglón que su CUPS (13-11-2026).

Prueba y error de «Analizar glosa» con los escritos reales de la quinta corrida de la
batería «al límite». En las glosas de varias causales, la vista previa («Lo que el motor
leyó en la glosa») decía, en las cuatro (L086 a L089):

    Servicio: ESTUDIO FIRMADA POR EL RADIOLOGO - CUPS

Es un pedazo de la causal SO0803 («NO SE ADJUNTA LA LECTURA DEL ESTUDIO FIRMADA POR EL
RADIOLOGO - CUPS 870601 …»), no el servicio. Y eso mismo **quedaba guardado** en la glosa
(`servicio_descripcion`), que el Excel radicable pone en la columna del servicio y el
Formato DGH usa cuando la glosa no trae sus renglones.

La causa: el CUPS se leía bien, pero la descripción se buscaba aparte, por palabras
sueltas («CONSULTA…», «ESTUDIO…», «CIRUGÍA…») en todo el texto. Gana la primera que
aparece, sea de la causal que sea. En 93 de los 100 casos de la batería 5, lo guardado no
era el servicio del renglón: casi siempre quedaba vacío, a veces con «- Valor obje…»
pegado al final y a veces recortado.

Ahora, cuando el CUPS tiene su renglón («CUPS 868703 - GLUTEOPLASTIA DE AUMENTO CON
DISPOSITIVO - Valor objetado: $ …»), la descripción sale de ese mismo renglón. Si no lo
tiene, se busca como antes.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.utils.parsers_glosa import _extraer_cups_servicio, _servicio_del_renglon_del_concepto

RAIZ = Path(__file__).resolve().parents[2]
CASOS = {
    c["id"]: c
    # 30-11-2026: las respuestas de la IA de estas pruebas se grabaron con los casos de la
    # batería como era antes de la malla del 18-11-2026 (la copia fija de abajo). La de
    # `tools/` se volvió a generar con la malla nueva y sus casos cambiaron.
    for c in json.loads(
        (RAIZ / "tests" / "test_services" / "bateria_ia_casos_5_grabada.json").read_text(
            encoding="utf-8"
        )
    )["casos"]
}


class TestLasDeVariasCausales:
    @pytest.mark.parametrize(
        ("caso", "cups", "servicio"),
        [
            ("L089", "868703", "GLUTEOPLASTIA DE AUMENTO CON DISPOSITIVO"),
            ("L087", "868206", "RITIDECTOMIA SUBPERIOSTICA"),
        ],
    )
    def test_el_servicio_es_el_del_renglon_de_su_cups(self, caso, cups, servicio):
        assert _extraer_cups_servicio(CASOS[caso]["glosa"], "") == (cups, servicio)

    @pytest.mark.parametrize("caso", ["L086", "L087", "L088", "L089"])
    def test_ninguna_se_queda_con_el_pedazo_de_otra_causal(self, caso):
        _cups, servicio = _extraer_cups_servicio(CASOS[caso]["glosa"], "")
        assert "FIRMADA POR EL RADIOLOGO" not in servicio


class TestSinBasuraPegada:
    def test_sin_el_valor_objetado_al_final(self):
        """L011: se guardaba «RESONANCIA MAGNETICA DE COLUMNA CERVICAL SIMPLE - Valor
        obje…»."""
        cups, servicio = _extraer_cups_servicio(CASOS["L011"]["glosa"], "")
        assert (cups, servicio) == ("883210", "RESONANCIA MAGNETICA DE COLUMNA CERVICAL SIMPLE")

    def test_y_no_se_queda_vacio_cuando_el_renglon_lo_dice(self):
        """L001: el renglón dice el servicio y se guardaba vacío."""
        cups, servicio = _extraer_cups_servicio(CASOS["L001"]["glosa"], "")
        assert (cups, servicio) == ("870602", "RADIOGRAFIA CAVUM FARINGEO")


def test_en_toda_la_bateria_el_servicio_es_el_del_renglon():
    """En los 100 casos: si el CUPS leído tiene su renglón, el servicio es el de ese
    renglón. Antes no lo era en 93."""
    distintos = []
    for cid, caso in CASOS.items():
        cups, servicio = _extraer_cups_servicio(caso["glosa"], "")
        renglon = _servicio_del_renglon_del_concepto(caso["glosa"], cups)
        if renglon and renglon[0].upper() == cups.upper() and renglon[1]:
            if servicio != renglon[1].strip(" .,;:–—-"):
                distintos.append((cid, servicio, renglon[1]))
    assert distintos == []


class TestLoQueYaEstabaBienSigueIgual:
    def test_sin_renglon_se_busca_como_antes(self):
        t = "FA0202 - 890602 - CONSULTA DE URGENCIAS por valor de $120.000"
        cups, servicio = _extraer_cups_servicio(t)
        assert cups == "890602"
        assert "CONSULTA DE URGENCIAS" in servicio

    def test_sin_cups_no_se_inventa_servicio(self):
        assert _extraer_cups_servicio("TA0801 - Glosa genérica sin CUPS") == ("", "")


# La vista previa de la pantalla, con la misma glosa:
# tests/test_api/test_preview_dice_el_servicio_de_su_renglon.py
