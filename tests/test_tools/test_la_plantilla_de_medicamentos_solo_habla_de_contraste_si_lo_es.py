"""El texto del medio de contraste solo va en las glosas de medio de contraste (23-11-2026).

La plantilla INSUMO_MEDICAMENTO de `tools/glosas_dispensario/glosa_motor.py` se
escribió para el medio de contraste: la AU0701 de julio de 2026 y el
iobitridol del Dispensario (FA0701, «SE OBJETA MEDIO DE CONTRASTE UTILIZADO…»).
Dice «el medio de contraste facturado fue administrado… para la realización del
estudio radiológico contrastado…».

La regla 8 de `clasificar` se la daba a cualquier medicamento: «MEDICAMENTO»
con «CANTIDAD» en cualquier parte del texto. El encabezado que antepone el DGH
a una FA0701 trae las dos palabras («LOS CARGOS POR MEDICAMENTOS O APME …
PRESENTAN DIFERENCIAS CON LAS CANTIDADES QUE FUERON FACTURADAS»), así que toda
glosa de medicamentos decía que era un medio de contraste. También la que
alegaba precio, que es de tarifa.

Lo que se prueba:
- los dos casos reales del iobitridol siguen con el texto del contraste, igual
  que antes;
- el contraste se reconoce por la glosa o por el nombre del servicio;
- un medicamento que no es contraste recibe un texto que no lo nombra;
- si la entidad alega precio, la glosa es de tarifa;
- la plantilla sigue nombrando sus soportes como pide el P-117.

Solo los dos del iobitridol son casos reales, guardados en las pruebas del
motor. Las demás glosas de medicamentos son de prueba: todavía no ha llegado
una FA0701 real que no sea de contraste.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "glosas_dispensario"))

import glosa_motor as gm  # noqa: E402

# Los dos textos reales del iobitridol del Dispensario, como los guardan las
# pruebas del motor (test_no_le_lleve_la_contraria_al_papel.py y
# test_medidas_que_nadie_conto.py).
IOBITRIDOL = [
    "FA0701 - Los cargos por Medicamentos o APME presentan diferencias con las cantidades facturadas - "
    "CUPS 224249-2 - IOBITRIDOL 300MG/50ML (XENETIX) ( EQUIVALENTE A 30%P/V DE YODO) - SE OBJETA MEDIO "
    "DE CONTRASTE UTILIZADO SEGUN NOTA OPERATORIA SE UTILIZA 40CC.",
    "FA0701 - Los cargos por Medicamentos o APME que vienen relacionados en los soportes de cobro, "
    "presentan diferencias con las cantidades que fueron facturadas - CUPS 224249-2 - IOBITRIDOL "
    "300MG/50ML (XENETIX) ( EQUIVALENTE A 30%P/V DE YODO) - Valor objetado: $ 103.000 - SE OBJETA MEDIO "
    "DE CONTRASTE UTILIZADO SEGUN NOTA OPERATORIA SE UTILIZA 40CC LA HOJA DE GASTOS REGISTRA FRASCO DE "
    "100 ML 50 ML POR LO TANTO NO SE RECONOCE COBRO DE 4 UNIDADES.",
]
# El encabezado que el DGH antepone a una FA0701.
CAB = (
    "FA0701 FACTURACION-MEDICAMENTOS - LOS CARGOS POR MEDICAMENTOS O APME QUE VIENEN RELACIONADOS O "
    "JUSTIFICADOS EN LOS SOPORTES DE COBRO PRESENTAN DIFERENCIAS CON LAS CANTIDADES QUE FUERON "
    "FACTURADAS: "
)
CONTRASTE = "MEDIO DE CONTRASTE FACTURADO"


def _escrito(code, serv, obs, con_contrato=False):
    return gm.redactar("HUS0000000001", code, "X1", serv, 5000, obs, con_contrato=con_contrato)


@pytest.mark.parametrize("obs", IOBITRIDOL)
def test_el_iobitridol_real_sigue_con_el_texto_del_contraste(obs):
    texto, tipo = _escrito("FA0701", "IOBITRIDOL 300MG/50ML (XENETIX)", obs)
    assert tipo == "INSUMO_MEDICAMENTO"
    assert CONTRASTE in texto


@pytest.mark.parametrize("con_contrato", [False, True])
def test_un_medicamento_que_no_es_contraste_no_lo_nombra(con_contrato):
    obs = CAB + "SE FACTURAN 10 AMPOLLAS Y SE ADMINISTRAN 8 SE GLOSAN 2$5000"
    texto, tipo = _escrito("FA0701", "DIPIRONA 1 G AMPOLLA", obs, con_contrato)
    assert tipo == "INSUMO_MEDICAMENTO"
    assert "CONTRASTE" not in texto and "RADIOLÓGICO" not in texto
    assert "EL MEDICAMENTO FACTURADO FUE ORDENADO POR EL MÉDICO TRATANTE" in texto
    assert "EL HOSPITAL PONE A DISPOSICIÓN DE LA ENTIDAD LA ORDEN MÉDICA" in texto
    # La petición va una sola vez: la pone el cierre.
    assert texto.count("SE SOLICITA EL LEVANTAMIENTO") == 1
    assert "[[" not in texto


def test_el_contraste_se_reconoce_tambien_por_el_nombre_del_servicio():
    obs = CAB + "SE FACTURAN 2 FRASCOS Y SE USA 1$90000"
    texto, _ = _escrito("FA0701", "IOHEXOL 350 MG/ML FRASCO 100 ML", obs)
    assert CONTRASTE in texto


def test_si_la_entidad_alega_precio_es_tarifa():
    obs = CAB + "SE GLOSA MAYOR VALOR COBRADO SE RECONOCE SEGUN SOAT$500"
    assert gm.clasificar("FA0701", obs) == "TARIFA"


@pytest.mark.parametrize(
    "serv, obs, contraste",
    [
        (
            "IOBITRIDOL 300MG/50ML",
            "SE OBJETA CANTIDAD DE MEDIO DE CONTRASTE MEDICAMENTO SUMINISTRADO NO AUTORIZADO",
            True,
        ),
        (
            "CEFAZOLINA 1 G",
            "SE OBJETA CANTIDAD DE MEDICAMENTO SUMINISTRADO MAYOR A LA AUTORIZADA",
            False,
        ),
    ],
)
def test_la_au0701_para_la_que_se_hizo_la_plantilla(serv, obs, contraste):
    texto, tipo = _escrito("AU0701", serv, obs)
    assert tipo == "INSUMO_MEDICAMENTO"
    assert (CONTRASTE in texto) is contraste


def test_la_plantilla_sin_dato_es_la_de_siempre():
    """`arg` sin la glosa devuelve el texto del contraste, como antes."""
    assert "medio de contraste facturado" in gm.arg("INSUMO_MEDICAMENTO")
    assert gm.es_medio_de_contraste("SE OBJETA GADOLINIO") and not gm.es_medio_de_contraste(
        "DIPIRONA"
    )
