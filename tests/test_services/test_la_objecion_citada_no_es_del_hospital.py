"""La objeción citada de la entidad no es una afirmación del hospital (24-11-2026).

La batería de 58 casos sin IA (`tools/medir_bateria_sin_ia.py`) dejó NO LISTO los
casos N05, N06 y N07 por «afirma la vigencia o la tarifa del contrato sin la fecha
del servicio». El escrito decía «LA ENTIDAD OBJETA: TARIFA CONTRATADA CON EPS
FAMISANAR…»: la frase partida en los dos puntos perdía el «la entidad objeta» y se
leía como dicha por el hospital. Una IA de verdad que cite la objeción caía igual.
"""

from __future__ import annotations

import pytest

from app.services.contrato_sin_fecha import afirmaciones_del_contrato


@pytest.mark.parametrize(
    "escrito",
    [
        "ESE HUS NO ACEPTA LA GLOSA TA0801. LA ENTIDAD OBJETA: TARIFA CONTRATADA CON EPS "
        "FAMISANAR PARA EL SERVICIO BILIRRUBINAS TOTAL Y DIRECTA. EL HOSPITAL NO COMPARTE "
        "ESA OBJECIÓN.",
        "ESE HUS NO ACEPTA LA GLOSA TA5801. FAMISANAR SEÑALA: LA TARIFA PACTADA ES MENOR. "
        "EL HOSPITAL NO COMPARTE ESA OBJECIÓN.",
    ],
)
def test_lo_que_dice_la_entidad_con_dos_puntos_no_cuenta(escrito):
    assert afirmaciones_del_contrato(escrito, "FAMISANAR EPS") == []


@pytest.mark.parametrize(
    "escrito",
    [
        "EL HOSPITAL CONSIDERA: LA TARIFA CONTRATADA CON FAMISANAR ES DE $ 12.200.",
        "ESE HUS NO ACEPTA LA GLOSA TA0801. LA TARIFA CONTRATADA CON FAMISANAR ES DE $ 12.200.",
    ],
)
def test_lo_que_afirma_el_hospital_sigue_contando(escrito):
    assert afirmaciones_del_contrato(escrito, "FAMISANAR EPS")
