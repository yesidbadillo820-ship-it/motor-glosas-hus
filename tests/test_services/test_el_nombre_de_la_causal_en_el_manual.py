"""P-55 (G-73, 09-12-2026): el nombre de la causal como lo trae el Manual.

MG-05: cuenta lo que escribe la entidad, no el nombre de la causal copiado del Manual.
Para AU0102 y AU3803 el motor solo tenía un resumen, y el del AU3803 dice «(no aplica
en urgencias)»: en «AU3803 - TRASLADO ASISTENCIAL DE URGENCIA SIN AUTORIZACION» no se
sabía si esa urgencia la escribió la entidad. Yesid, el 09-12-2026: «R: de acuerdo con
las 54»; lo propuesto era «Claude lo busca en el Anexo 3 publicado y lo deja en el
catálogo».

El Anexo Técnico No. 3 de la Res. 2284 de 2023 (Manual Único de Devoluciones, Glosas y
Respuestas), en la tabla de las glosas por autorización, dice:
- AU0102: «El servicio de internación donde se produjo la estancia no corresponde al
  autorizado».
- AU38, «Traslado asistencial de pacientes», con la nota «No aplica en el caso de
  traslado asistencial de pacientes en condición de urgencias»; AU3803: «El traslado
  asistencial de pacientes no cuenta con la autorización».

Ningún nombre trae la urgencia: si la entidad la mete en el nombre, es de ella, y el
art. 168 de la Ley 100 viene al caso. La nota del Manual, copiada o resumida, no cuenta.
"""

from __future__ import annotations

import pytest

from app.services.catalogo_glosas import (
    NOMBRE_EN_EL_MANUAL,
    NOTA_EN_EL_MANUAL,
    el_manual_nombra_la_urgencia,
    tiene_nota_en_el_manual,
)
from app.services.glosa_ia_prompts import (
    dato_del_art_168,
    el_art_168_viene_al_caso,
    la_urgencia_viene_al_caso,
)


class TestElCatalogo:
    def test_los_nombres_del_anexo_3(self):
        assert NOMBRE_EN_EL_MANUAL["AU0102"] == (
            "El servicio de internación donde se produjo la estancia no corresponde al autorizado"
        )
        assert NOMBRE_EN_EL_MANUAL["AU3803"] == (
            "El traslado asistencial de pacientes no cuenta con la autorización"
        )
        assert NOTA_EN_EL_MANUAL["AU38"] == (
            "No aplica en el caso de traslado asistencial de pacientes en condición de urgencias"
        )

    def test_ninguno_nombra_la_urgencia(self):
        assert el_manual_nombra_la_urgencia("AU0102") is False
        assert el_manual_nombra_la_urgencia("au3803") is False
        # Sin el nombre oficial en el catálogo, no se sabe.
        assert el_manual_nombra_la_urgencia("FA0101") is None

    def test_la_nota_es_del_concepto(self):
        assert tiene_nota_en_el_manual("AU3803") and tiene_nota_en_el_manual("AU3801")
        assert not tiene_nota_en_el_manual("AU0102")


@pytest.mark.parametrize(
    "glosa",
    [
        "AU3803 - TRASLADO ASISTENCIAL DE URGENCIA SIN AUTORIZACION",
        "AU3803 - TRASLADO ASISTENCIAL DE URGENCIAS SIN AUTORIZACION - VALOR $ 250.000",
        "AU0102 - SERVICIO DE INTERNACION DE URGENCIAS NO CORRESPONDE AL AUTORIZADO",
    ],
)
def test_la_urgencia_metida_en_el_nombre_es_de_la_entidad(glosa):
    assert la_urgencia_viene_al_caso(glosa)
    assert el_art_168_viene_al_caso(glosa)
    codigo = glosa[:6]
    assert "ART. 168 DE LA LEY 100 (URGENCIAS) — VIENE AL CASO" in dato_del_art_168(codigo, glosa)


@pytest.mark.parametrize(
    "glosa",
    [
        # El resumen del catálogo, con la nota del Manual resumida.
        "AU3803 - TRASLADO ASISTENCIAL SIN AUTORIZACION (NO APLICA EN URGENCIAS) - SE OBJETA "
        "EL TRASLADO EN AMBULANCIA BASICA SIN AUTORIZACION PREVIA DE LA EPS",
        # El nombre y la nota, copiados del Manual.
        "AU3803 - EL TRASLADO ASISTENCIAL DE PACIENTES NO CUENTA CON LA AUTORIZACION. NO "
        "APLICA EN EL CASO DE TRASLADO ASISTENCIAL DE PACIENTES EN CONDICION DE URGENCIAS",
        "AU3803 - El traslado asistencial de pacientes no cuenta con la autorización",
        # La entidad lo dice, pero dice también que fue programado.
        "AU3803 - TRASLADO ASISTENCIAL DE URGENCIA SIN AUTORIZACION - TRASLADO PROGRAMADO",
    ],
)
def test_lo_que_es_del_manual_no_cuenta(glosa):
    assert not la_urgencia_viene_al_caso(glosa)
    assert not el_art_168_viene_al_caso(glosa)


def test_en_un_regimen_del_279_tampoco_el_168():
    """La urgencia es de la entidad, pero en el FOMAG el art. 168 no se cita (H09)."""
    glosa = "AU3803 - TRASLADO ASISTENCIAL DE URGENCIA SIN AUTORIZACION"
    assert la_urgencia_viene_al_caso(glosa)
    assert not el_art_168_viene_al_caso(glosa, "FOMAG MAGISTERIO")


def test_sin_nombre_oficial_sigue_igual():
    """FA0101 no tiene nombre oficial en el catálogo: la urgencia de su nombre sigue
    siendo copia del Manual, como desde el 13-10 (N19)."""
    assert not la_urgencia_viene_al_caso(
        "FA0101 - ESTANCIA U OBSERVACION DE URGENCIAS - SE FACTURAN 5 DIAS Y SON 4"
    )
