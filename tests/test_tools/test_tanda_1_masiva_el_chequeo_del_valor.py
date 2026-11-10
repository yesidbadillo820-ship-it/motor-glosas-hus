"""El chequeo del valor de la batería leía la plata como dígitos sueltos.

10-11-2026, tanda 1 de la batería masiva (M076, M092 y M100): el motor dejó el
valor como venía en la glosa, «$ 2.499.900,00», y el chequeo marcó falla porque
comparaba «249990000» con «2499900». Es la misma plata. Desde ese día compara
montos con el lector único de pesos (`tools/_dinero.py`).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import probar_ia as pia  # noqa: E402

CASO = {
    "id": "M076",
    "titulo": "el valor viene escrito «$ 2.499.900,00»",
    "eps": "POSITIVA",
    "glosa": "TA5801 - SE RECONOCE LA TARIFA PACTADA - Valor objetado: $ 2.499.900,00",
    "codigos": ["TA5801"],
    "chequeos": ["valor_principal"],
    "valor_principal": "$ 2.499.900",
}


def _corrida(valor_objetado: str) -> dict:
    texto = "ESE HUS NO ACEPTA LA GLOSA TA5801. SE SOLICITA EL LEVANTAMIENTO DE LA GLOSA."
    return {
        "ok": True,
        "argumento": texto,
        "bloques": [texto],
        "resultado": {"valor_objetado": valor_objetado, "dictamen": texto},
    }


@pytest.mark.parametrize("dado", ["$ 2.499.900,00", "$ 2.499.900", "2499900", "$2.499.900,0"])
def test_la_misma_plata_escrita_distinto_pasa(dado):
    assert pia.revisar(CASO, _corrida(dado))["valor_principal"] is None


@pytest.mark.parametrize("dado", ["$ 249.990.000", "$ 2.499.000", "$ 0", ""])
def test_otra_plata_sigue_siendo_falla(dado):
    falla = pia.revisar(CASO, _corrida(dado))["valor_principal"]
    assert falla and "era $ 2.499.900" in falla
