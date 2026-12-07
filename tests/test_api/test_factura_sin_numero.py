"""Una factura sin un solo número no es factura (07-12-2026).

El 01-12 un análisis de FAMISANAR llegó con «HUS» en el campo «N° Factura». El motor
la tomó por buena: no rescató la del texto de la glosa y buscó el RIPS de la factura
«HUS», que no existe. Lo mostró `MEDIR_TIEMPOS_DE_ANALIZAR --rips` en el PC del motor.
Ahora va como vacía, y la ruta la rescata del texto igual que con el campo vacío.

El servidor de radicación y el análisis con la IA de mentiras son los de
`test_revision_d_factura.py`. Los textos son inventados, sin pacientes reales.
"""

from __future__ import annotations

import pytest

from app.models.schemas import GlosaInput
from tests.test_api.test_revision_d_factura import (
    AU0601,
    FECHA_DE_LA_FILA,
    LA_DE_LA_FILA,
    _analizar,
    _servidor,
)


def _con_factura(escrita):
    return GlosaInput(
        eps="NUEVA EPS", etapa="INICIAL", tabla_excel="TA0201 TARIFA", numero_factura=escrita
    )


@pytest.mark.parametrize("escrita", ["HUS", " hus ", "N/A", "s/n"])
def test_sin_un_numero_va_como_vacia(escrita):
    assert _con_factura(escrita).numero_factura == ""


@pytest.mark.parametrize("escrita", ["", "   ", None])
def test_el_campo_en_blanco_queda_como_venia(escrita):
    """Lo que ya llegaba vacío no cambia: de eso depende que volver a analizar la
    misma fila sin factura no la duplique (`test_revision_d_factura.py`)."""
    assert _con_factura(escrita).numero_factura == escrita


@pytest.mark.parametrize("escrita", ["HUS0000547913", "547913", "FE-12345"])
def test_con_numero_queda_como_vino(escrita):
    assert _con_factura(escrita).numero_factura == escrita


def test_hus_sin_numero_se_rescata_del_texto(client, monkeypatch, tmp_path):
    """Con «HUS» en el campo, el motor toma la factura de la fila, con la fecha de su
    RIPS, como si el campo hubiera llegado vacío."""
    _servidor(monkeypatch, tmp_path, [LA_DE_LA_FILA])
    _resp, fechas = _analizar(
        client, monkeypatch, f"HUS0000{LA_DE_LA_FILA}\t{AU0601}", numero_factura="HUS"
    )
    assert (f"HUS0000{LA_DE_LA_FILA}", FECHA_DE_LA_FILA) in fechas, fechas
    assert all(f != "HUS" for f, _ in fechas), fechas
