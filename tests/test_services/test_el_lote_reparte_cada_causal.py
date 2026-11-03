"""Cada causal con lo suyo en las glosas del Excel de recepción (03-11-2026).

Yesid, 03-11-2026: «dale, arregla también la parte del TA0301». La
HUS0000569605 (lote del 03-11) trae un TA0301 —una interconsulta de anestesia,
890426, $1.779, «RECONOCIDA A TARIFAS SOAT UBV COD 39140 EN ATENCION SIN
CONTRATO»— y siete SO4201 de material de osteosíntesis. El escrito contestó el
TA0301 como si fuera osteosíntesis: con $507.420 (el valor de un pin), la
Res. 194 y «LA ENTIDAD RECLAMA FACTURA DE COMPRA NO».

La causa: con el texto que arma la importación («CONCEPTO n: …»),
`valores_por_codigo` no repartía la plata y `tramo_del_codigo` devolvía vacío,
así que el código principal leía la glosa entera. El texto de la importación
ya trae cada causal en su bloque, con su valor: se lee de ahí.
"""

from __future__ import annotations

from app.services import multi_codigo as mc
from tests.test_services.test_la_factura_de_compra_en_el_lote import BASE, INSERTO, _lote

ANESTESIA = (
    "TA0301",
    "890426",
    "INTERCONSULTA POR ESPECIALISTA EN ANESTESIOLOGIA",
    1779,
    "TA0301 TARIFAS-HONORARIOS PROFESIONALES EN PROCEDIMIENTOS - LOS CARGOS POR HONORARIOS "
    "PROFESIONALES: SE OBJETA MVC EN INTERCONSULTA ESPECIALIZADA RECONOCIDA A TARIFAS SOAT UBV "
    "COD 39140 EN ATENCION SIN CONTRATO$1779",
)
CODIGOS = ["TA0301", "SO4201"]


def _texto():
    # Como lo lee el motor: en mayúsculas (`glosa_service`, `texto_base`).
    return _lote(ANESTESIA, INSERTO, BASE).upper()


def test_la_plata_de_cada_causal():
    assert mc.valores_por_codigo(_texto(), CODIGOS) == {
        "TA0301": "$ 1.779",
        "SO4201": "$ 1.235.220",
    }


def test_el_ta0301_lee_solo_lo_suyo():
    tramo = mc.tramo_del_codigo(_texto(), "TA0301", CODIGOS)
    assert "890426" in tramo and "39140" in tramo
    assert "FMO01645" not in tramo and "FACTURA DE COMPRA" not in tramo


def test_el_so4201_lee_sus_dos_renglones():
    tramo = mc.tramo_del_codigo(_texto(), "SO4201", CODIGOS)
    assert "FMO01645" in tramo and "FMO01644" in tramo and "890426" not in tramo


def test_el_cups_del_tramo():
    assert mc.cups_del_tramo(mc.tramo_del_codigo(_texto(), "TA0301", CODIGOS)) == "890426"
    # Con dos servicios distintos en la misma causal no se escoge uno.
    assert mc.cups_del_tramo(mc.tramo_del_codigo(_texto(), "SO4201", CODIGOS)) == ""


def test_un_bloque_sin_valor_no_se_reparte():
    roto = _texto().replace("VALOR OBJETADO: $1.779\n", "")
    assert mc.valores_por_codigo(roto, CODIGOS) == {}
    assert mc.tramo_del_codigo(roto, "TA0301", CODIGOS) == ""
