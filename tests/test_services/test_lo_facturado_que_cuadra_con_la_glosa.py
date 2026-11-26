"""Lo facturado que trae la glosa no se bota cuando cuadra con lo demás (26-11-2026).

Los dos TA0801 de la HUS0000577566 (FAMISANAR). La glosa del 881332 dice «SE
OBJETA DIFERENCIA DE $ 100 DE 1 UNIDAD(ES), VALOR UNITARIO CONTRATADO … 204,200
… VALOR UNITARIO FACTURADO POR IPS $ 204,300». En la misma pantalla:

- el escrito (bien): «EL VALOR UNITARIO FACTURADO ($ 204.300) COINCIDE EXACTAMENTE
  CON LA TARIFA PACTADA»;
- el recuadro «Lo que usted va a auditar»: «Facturado por el HUS: no se pudo leer»;
- el cuadro de la tarifa: «❔ Falta el valor facturado … NO se puede afirmar que
  la glosa sea injustificada sin esa cifra».

La causa: `evaluar_glosa_tarifa` bota lo facturado cuando pasa de 50 veces lo
objetado, para no creerle a un total de factura mal leído. $ 204.300 contra
$ 100 son 2.043 veces. La primera consulta, la que alimenta el escrito, no
conoce lo objetado y no lo botaba; la segunda, la del recuadro y el cuadro, sí.

Ahora no se bota cuando lo facturado menos lo reconocido, por un número entero
de unidades, da lo objetado: las tres cifras vienen de la misma glosa y cierran.
El texto de la glosa es el real del lote; no trae datos de pacientes.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.api.routers.analizar import (
    _evidencia_de_la_tarifa,
    _extraer_cups_servicio,
    _extraer_valores_glosa,
)
from app.services.tarifa_lookup_service import _cuadra_por_unidades, evaluar_glosa_tarifa
from app.utils.parsers_glosa import _generar_banner_tarifa_html

GLOSA_881332 = (
    "TA0801 - Los cargos por apoyo diagnóstico que vienen relacionados o justificados en los "
    "soportes de cobro presentan diferencias con los valores pactados o establecidos por la "
    "norma - CUPS 881332S1 - VIAS URINARIAS (RIÑONES - VEJIGA Y PROSTATA TRANSBDOMINAL) - "
    "Valor objetado: $ 100 - TA0801 Los cargos por apoyo diagnóstico que vienen relacionados o "
    "justificados en los soportes de cobro presentan diferencias con los valores pactados o "
    "establecidos por la norma SE REALIZA OBJECIÓN POR MAYOR VALOR COBRADO DE ACUERDO A TARIFA "
    "CONTRATADA CON EPS FAMISANAR PARA EL SERVICIO ECOGRAFIA DE VIAS URINARIAS (RIÑONES, VEJIGA "
    "Y PROSTATA TRANSABDOMINAL) CÓDIGO 881332 SE RECONOCE LO AUTORIZADO; SE OBJETA DIFERENCIA "
    "DE $ 100 DE 1 UNIDAD(ES), VALOR UNITARIO CONTRATADO PARA LA FECHA DE PRESTACIÓN DEL "
    "SERVICIO CON EPS FAMISANAR 204,200 EQUIVALENTE A TARIFA SOAT_UVB-2026 + -5%VALOR UNITARIO "
    "FACTURADO POR IPS $ 204,300$100"
)


def _tarifa(**kw):
    datos = {
        "id": 11,
        "eps": "FAMISANAR",
        "codigo_cups": "881332",
        "codigo_ips": None,
        "descripcion": "ECOGRAFIA DE VIAS URINARIAS (RIÑONES - VEJIGA Y PROSTATA TRANSABDOMINAL)",
        "contrato_numero": "S-13-1-03-1-04958",
        "valor_pactado": 204300.0,
        "tipo_tarifa": "VALOR_FIJO",
        "factor_ajuste": 0.0,
        "modalidad": "UVB POR GRUPOS",
        "fuente_archivo": "PROPUESTA_2026_BASE_FINAL_FAMISANAR.xlsx",
        "vigencia_desde": None,
        "vigencia_hasta": None,
        "activa": 1,
    }
    datos.update(kw)
    return SimpleNamespace(**datos)


def _db(tarifa):
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.first.return_value = tarifa
    db.query.return_value = q
    return db


def _como_la_segunda_consulta(glosa: str, objetado: float, tarifa=None) -> dict:
    """Lo que hace `_agregar_banner_tarifa_post` con la glosa y lo objetado del caso."""
    cups, _ = _extraer_cups_servicio(glosa, "", montos_excluir=[objetado, 0.0])
    leidos = _extraer_valores_glosa(glosa, cups=cups)
    return evaluar_glosa_tarifa(
        _db(tarifa or _tarifa()),
        eps="FAMISANAR",
        cups=cups,
        valor_facturado=leidos["facturado"],
        valor_objetado=objetado,
        valor_reconocido=leidos["reconocido"],
        motivo_glosa=glosa,
    )


def test_el_881332_conserva_lo_facturado_que_trae_la_glosa():
    r = _como_la_segunda_consulta(GLOSA_881332, 100.0)
    assert r["valor_facturado"] == 204300.0
    assert r["facturado_asumido"] is False
    assert r["recomendacion"]["accion"] == "DEFENDER_TOTAL"


def test_el_recuadro_y_el_cuadro_dicen_lo_mismo_que_el_escrito():
    r = _como_la_segunda_consulta(GLOSA_881332, 100.0)
    cifras = _evidencia_de_la_tarifa(r)["las_cifras_del_caso"]
    assert cifras["facturado"] == 204300.0
    assert cifras["diferencia"] == 0
    assert "el valor facturado" not in cifras["no_se_pudo_leer"]
    cuadro = _generar_banner_tarifa_html(r)
    assert "no registrado en el caso" not in cuadro
    assert "NO se puede afirmar" not in cuadro
    assert "204.300" in cuadro


@pytest.mark.parametrize(
    "facturado,reconocido,objetado,cuadra",
    [
        (204300.0, 204200.0, 100.0, True),  # el 881332: una unidad
        (103500.0, 103300.0, 200.0, True),  # el 906442 de la misma factura
        (204300.0, 204200.0, 300.0, True),  # tres unidades de $ 100
        (204300.0, 204200.0, 150.0, False),  # no da un número entero de unidades
        (5_000_000.0, 0.0, 100.0, False),  # sin lo reconocido no hay con qué cuadrar
        (5_000_000.0, 204200.0, 100.0, False),  # un total de factura mal leído
        (204300.0, 204300.0, 100.0, False),  # sin diferencia no hay unidades
    ],
)
def test_cuadra_por_unidades(facturado, reconocido, objetado, cuadra):
    assert _cuadra_por_unidades(facturado, reconocido, objetado) is cuadra


def test_un_total_mal_leido_se_sigue_botando():
    """Para eso estaba la regla de las 50 veces, y sigue igual."""
    r = evaluar_glosa_tarifa(
        _db(_tarifa()),
        eps="FAMISANAR",
        cups="881332",
        valor_facturado=5_000_000.0,
        valor_objetado=100.0,
        valor_reconocido=204200.0,
    )
    assert r["valor_facturado"] != 5_000_000.0
