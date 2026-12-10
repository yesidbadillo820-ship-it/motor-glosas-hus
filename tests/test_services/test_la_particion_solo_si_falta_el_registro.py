"""P-101 (G-73, 09-12-2026): la partición por dosis, solo si la glosa reclama el registro.

El párrafo fijo de la partición dice «SE DEJA CONSTANCIA DE QUE LA PREMISA DE LA OBJECIÓN
—LA AUSENCIA TOTAL DE REGISTRO DE ADMINISTRACIÓN— ES CONTRARIA A LO QUE ACREDITAN LOS
SOPORTES». En las glosas de pertinencia (PE) y las clínicas (CL) que solo dicen «POR 14
DOSIS», eso le atribuía a la entidad algo que su glosa no dice.

Yesid, 09-12-2026: «R: de acuerdo con las 54». Quedó: «Solo cuando la glosa habla de falta
de registro de la administración; las CL las contestan las médicas (MG-26)». Sin partición
posible tampoco hay duda que frenar (`_dosis_en_duda`): lo propuso Claude.

Las glosas son inventadas, con la forma de las de la batería.
"""

from __future__ import annotations

import pytest

from app.services import glosa_service as gs

GLOSA_SO = (
    "SO0102 | HUS0000602741 | ALIANZA MEDELLIN ANTIOQUIA EPS SAS\n"
    "FALTA SOPORTE DE LA ATENCION. NO SE EVIDENCIA REGISTRO DE ADMINISTRACION\n"
    "DEL MEDICAMENTO MEROPENEM 1G FACTURADO POR 18 DOSIS. SE GLOSA EL TOTAL.\n"
    "VALOR GLOSADO: $1.980.000"
)
GLOSA_PE = (
    "PE0101 | HUS0000602745 | NUEVA EPS\n"
    "PERTINENCIA: NO SE JUSTIFICA LA FORMULACION DE ENOXAPARINA 40 MG POR 10 DOSIS\n"
    "EN PACIENTE CON MOVILIDAD CONSERVADA. VALOR GLOSADO: $500.000"
)
GLOSA_CL = (
    "CL0101 | HUS0000602746 | SANITAS EPS\n"
    "NO PERTINENTE EL USO DE CEFTRIAXONA 1 G POR 10 DOSIS. NO SE JUSTIFICA LA\n"
    "ANTIBIOTICOTERAPIA PROLONGADA SEGUN LA EVOLUCION CLINICA. VALOR GLOSADO: $500.000"
)
GLOSA_CL_QUE_RECLAMA_EL_REGISTRO = (
    "CL0101 | HUS0000602746 | SANITAS EPS\n"
    "NO PERTINENTE EL USO DE CEFTRIAXONA 1 G POR 10 DOSIS Y NO SE EVIDENCIA LA\n"
    "ADMINISTRACION EN LA HISTORIA CLINICA. VALOR GLOSADO: $500.000"
)
ARG_15_DE_18 = "EL KARDEX DETALLA QUINCE (15) DOSIS DE MEROPENEM 1 G ADMINISTRADAS Y REGISTRADAS."
ARG_8_DE_10 = "EL KARDEX DETALLA OCHO (8) DOSIS ADMINISTRADAS Y REGISTRADAS."


def test_la_so_que_reclama_el_registro_se_sigue_partiendo():
    p = gs._particion_por_dosis(GLOSA_SO, ARG_15_DE_18, 1980000.0)
    assert p is not None and (p["soportadas"], p["facturadas"]) == (15, 18)
    assert "LA AUSENCIA TOTAL DE REGISTRO DE ADMINISTRACIÓN" in p["parrafo"]


@pytest.mark.parametrize("glosa", [GLOSA_PE, GLOSA_CL], ids=["pe", "cl"])
def test_la_pe_y_la_cl_que_no_lo_reclaman_ya_no_se_parten(glosa):
    # Lo único que lo impide es la regla nueva: la cifra se lee y daría partición.
    assert gs._leer_dosis(ARG_8_DE_10, 10).salida == "parte"
    assert gs._particion_por_dosis(glosa, ARG_8_DE_10, 500000.0) is None
    assert gs._dosis_en_duda(glosa, ARG_8_DE_10) is None


def test_lo_que_manda_es_lo_que_dice_la_glosa_no_el_codigo():
    p = gs._particion_por_dosis(GLOSA_CL_QUE_RECLAMA_EL_REGISTRO, ARG_8_DE_10, 500000.0)
    assert p is not None and (p["soportadas"], p["facturadas"]) == (8, 10)


@pytest.mark.parametrize(
    "texto, habla",
    [
        ("NO SE EVIDENCIA REGISTRO DE ADMINISTRACION DEL MEDICAMENTO", True),
        ("LA HISTORIA CLINICA APORTADA NO REGISTRA LA APLICACION", True),
        ("no se evidencia la administración de las 18 dosis", True),
        ("NO SE ENCUENTRAN LOS REGISTROS DE LA ADMINISTRACION", True),
        ("NO ANEXA KARDEX", True),
        ("SIN REGISTRO DE LAS DOSIS", True),
        ("NO ANEXA LA HOJA DE ADMINISTRACION DE MEDICAMENTOS", True),
        ("NO SE JUSTIFICA LA FORMULACION DE ENOXAPARINA 40 MG POR 10 DOSIS", False),
        ("NO PERTINENTE EL USO DE CEFTRIAXONA 1 G POR 14 DOSIS", False),
        ("", False),
        (None, False),
    ],
)
def test_reconoce_lo_que_reclama_la_glosa(texto, habla):
    assert gs._la_glosa_habla_del_registro_de_administracion(texto) is habla
